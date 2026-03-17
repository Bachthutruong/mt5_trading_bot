"""
╔══════════════════════════════════════════════════════════════╗
║    MODULE: NEWS ANALYZER v3.0 - Đa nguồn + NLP nâng cao     ║
╚══════════════════════════════════════════════════════════════╝

Nguồn dữ liệu:
  1. Finnhub API      — Tin tức forex/crypto + keyword matching
  2. Alpha Vantage    — NLP sentiment score (Bullish/Bearish/Neutral)
  3. MarketAux        — Entity-level sentiment (GOLD, USD, BTC)
  4. ForexFactory RSS — Lịch kinh tế (Event Blackout)

Kỹ thuật nâng cấp v3.0:
  ✅ Time-Decay Weighting  — Tin < 1h: 1.5×, 1-2h: 1.2×, 2-3h: 1.0×, 3-4h: 0.7×
  ✅ Sentiment Momentum    — Theo dõi xu hướng tâm lý qua 5 lần phân tích gần nhất
  ✅ Contradiction Detection — Phát hiện khi các nguồn mâu thuẫn nhau
  ✅ News Strength         — Phân loại STRONG_BULLISH/BULLISH/.../STRONG_BEARISH
  ✅ Dynamic Weight Adjust — Trọng số thay đổi theo chất lượng nguồn
  ✅ Keyword Weight        — Từ trong tiêu đề (2×) vs nội dung (1×)
  ✅ High Impact Filter    — Blackout trước/sau tin tức lớn

Thuật toán tổng hợp:
  - Mỗi nguồn đưa ra score từ -1.0 đến +1.0 (với time-decay)
  - Nhân trọng số động (Finnhub 35%, AlphaVantage 40%, MarketAux 25%)
  - Tính sentiment_trend từ lịch sử 5 lần gần nhất
  - Phát hiện contradiction nếu nguồn chênh > 0.5
  - Phân loại News Strength theo score
"""

import os
import re
import xml.etree.ElementTree as ET
import time
import requests
from collections import deque
from datetime import datetime, timedelta, timezone
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Tuple
from logger import setup_logger
from config import NEWS_CONFIG, CALENDAR_CONFIG, SIGNAL_CONFIG, SYMBOL


@dataclass
class NewsAnalysisResult:
    """Kết quả phân tích tin tức tổng hợp từ đa nguồn v3.0."""
    sentiment_score: float       # Điểm tổng hợp: -1.0 đến +1.0
    direction: str               # "BUY", "SELL", "NEUTRAL"
    confidence: str              # "HIGH", "MEDIUM", "LOW"
    news_count: int
    bullish_signals: int
    bearish_signals: int
    top_headlines: List[str]
    summary: str
    source_scores: Dict[str, float]   # Score từng nguồn để debug
    blackout_active: bool
    blackout_reason: str

    # ── Trường mới v3.0 ───────────────────────────────────────────────────────
    news_strength: str          # "STRONG_BULLISH", "BULLISH", "NEUTRAL", "BEARISH", "STRONG_BEARISH"
    sentiment_trend: str        # "IMPROVING", "STABLE", "DETERIORATING"
    contradiction: bool         # True nếu các nguồn mâu thuẫn nhau
    active_sources: int         # Số nguồn trả về dữ liệu

    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    # Chi tiết từng bài báo đã đọc: {source, title, url, published_at, score, sentiment, keywords}
    article_details: List[dict] = field(default_factory=list)


class NewsAnalyzer:
    """
    Phân tích tâm lý thị trường từ nhiều nguồn tin tức v3.0.
    Time-decay + Sentiment Momentum + Contradiction Detection.
    """

    FINNHUB_BASE      = "https://finnhub.io/api/v1"
    ALPHAVANTAGE_BASE = "https://www.alphavantage.co/query"
    MARKETAUX_BASE    = "https://api.marketaux.com/v1/news/all"

    def __init__(self):
        self.logger = setup_logger("NewsAnalyzer")

        # API keys
        self.finnhub_key    = NEWS_CONFIG["finnhub_api_key"]
        self.av_key         = NEWS_CONFIG["alphavantage_api_key"]
        self.marketaux_key  = NEWS_CONFIG["marketaux_api_key"]
        from config import FINNHUB_CAT
        self.finnhub_cat    = FINNHUB_CAT

        # Từ khóa
        self.kw_bullish = [k.lower() for k in NEWS_CONFIG["keywords_bullish"]]
        self.kw_bearish = [k.lower() for k in NEWS_CONFIG["keywords_bearish"]]

        # Cấu hình cơ bản
        self.max_age_h       = NEWS_CONFIG["news_max_age_hours"]
        self.news_count      = NEWS_CONFIG["news_count"]
        self.weights         = NEWS_CONFIG["source_weights"]
        self.cache_min       = NEWS_CONFIG["cache_minutes"]
        self.blackout_before = SIGNAL_CONFIG["news_blackout_before_min"]
        self.blackout_after  = SIGNAL_CONFIG["news_blackout_after_min"]

        # Cấu hình time-decay (v3.0)
        self.td_1h = NEWS_CONFIG.get("time_decay_1h", 1.5)
        self.td_2h = NEWS_CONFIG.get("time_decay_2h", 1.2)
        self.td_3h = NEWS_CONFIG.get("time_decay_3h", 1.0)
        self.td_4h = NEWS_CONFIG.get("time_decay_4h", 0.7)

        # Cấu hình contradiction
        self.contradiction_thresh = NEWS_CONFIG.get("contradiction_threshold", 0.5)

        # Cache kết quả hiện tại
        self._cache: Optional[NewsAnalysisResult] = None
        self._cache_time: Optional[datetime] = None

        # Lịch sử sentiment (để tính momentum) — lưu (timestamp, score)
        history_size = NEWS_CONFIG.get("sentiment_history_size", 5)
        self._sentiment_history: deque = deque(maxlen=history_size)

        # Lịch kinh tế cache
        self._calendar_events: List[dict] = []
        self._calendar_fetched: Optional[datetime] = None

        # AlphaVantage cache riêng (chỉ 25 calls/ngày free tier)
        # 2 bots × 12 calls/ngày = 24/ngày ≤ 25 ✓
        self._av_cache: Optional[tuple] = None
        self._av_cache_time: Optional[datetime] = None
        self._av_cache_min: int = 120   # Cache 2 giờ riêng cho AV

        # MarketAux rate-limit backoff (free tier 100 calls/tháng)
        self._maux_retry_after: Optional[datetime] = None

        self.logger.info(
            "NewsAnalyzer v3.0 | Finnhub + AlphaVantage + MarketAux | "
            "Time-decay + Momentum + Contradiction detection"
        )

    # ─── PHƯƠNG THỨC CHÍNH ────────────────────────────────────────────────────

    def analyze(self) -> NewsAnalysisResult:
        """Phân tích đa nguồn và trả về kết quả tổng hợp v3.0."""
        if self._is_cache_valid():
            self.logger.info("Sử dụng cache tin tức (còn hiệu lực).")
            return self._cache

        # ── Bước A: Kiểm tra lịch kinh tế ────────────────────────────────────
        blackout, blackout_reason = self._check_economic_calendar()
        if blackout:
            result = self._create_neutral_result(blackout_reason, blackout=True)
            self._update_cache(result)
            return result

        # ── Bước B: Lấy dữ liệu từ các nguồn ────────────────────────────────
        self.logger.info("Đang lấy tin tức từ đa nguồn (v3.0 time-decay)...")

        finnhub_score, finnhub_n, finnhub_bull, finnhub_bear, finnhub_lines, finnhub_articles = \
            self._analyze_finnhub()
        av_score,      av_n,      av_bull,      av_bear,      av_lines,      av_articles      = \
            self._analyze_alphavantage()
        maux_score,    maux_n,    maux_bull,    maux_bear,    maux_lines,    maux_articles    = \
            self._analyze_marketaux()

        # ── Bước C: Tổng hợp có trọng số động ────────────────────────────────
        total_n = finnhub_n + av_n + maux_n
        if total_n == 0:
            result = self._create_neutral_result("Không lấy được tin tức từ bất kỳ nguồn nào")
            self._update_cache(result)
            return result

        w_fn = self.weights["finnhub"]      if finnhub_n > 0 else 0
        w_av = self.weights["alphavantage"] if av_n      > 0 else 0
        w_mx = self.weights["marketaux"]    if maux_n    > 0 else 0
        w_total = w_fn + w_av + w_mx

        if w_total == 0:
            composite_score = 0.0
        else:
            composite_score = (
                finnhub_score * (w_fn / w_total) +
                av_score      * (w_av / w_total) +
                maux_score    * (w_mx / w_total)
            )

        composite_score = max(-1.0, min(1.0, composite_score))

        # ── Bước D: Phát hiện mâu thuẫn giữa các nguồn ───────────────────────
        contradiction = self._detect_contradiction(finnhub_score, av_score, maux_score,
                                                    finnhub_n, av_n, maux_n)

        # ── Bước E: Tính Sentiment Momentum ──────────────────────────────────
        self._sentiment_history.append((datetime.now(timezone.utc), composite_score))
        sentiment_trend = self._compute_sentiment_trend()

        # ── Bước F: Xác định hướng và độ tin cậy ─────────────────────────────
        from config import SIGNAL_CONFIG as SC
        threshold = SC.get("min_sentiment_score", 0.20)

        if composite_score >= threshold:
            direction = "BUY"
        elif composite_score <= -threshold:
            direction = "SELL"
        else:
            direction = "NEUTRAL"

        # Phân loại sức mạnh tín hiệu
        news_strength = self._classify_strength(composite_score)

        # Độ tin cậy: kết hợp nhiều yếu tố
        active_sources = sum(1 for n in [finnhub_n, av_n, maux_n] if n > 0)
        confidence = self._calc_confidence(
            composite_score, active_sources, contradiction, sentiment_trend
        )

        # ── Bước G: Gộp headlines nổi bật ────────────────────────────────────
        all_lines          = (finnhub_lines + av_lines + maux_lines)[:5]
        all_article_details = finnhub_articles + av_articles + maux_articles
        total_bull = finnhub_bull + av_bull + maux_bull
        total_bear = finnhub_bear + av_bear + maux_bear

        source_scores = {
            "finnhub":      round(finnhub_score, 3),
            "alphavantage": round(av_score,      3),
            "marketaux":    round(maux_score,    3),
            "composite":    round(composite_score, 3),
        }

        trend_str = {
            "IMPROVING":    "↗ Cải thiện",
            "STABLE":       "→ Ổn định",
            "DETERIORATING":"↘ Xấu đi",
        }.get(sentiment_trend, "→")

        summary = (
            f"Tâm lý {'BULLISH' if direction == 'BUY' else 'BEARISH' if direction == 'SELL' else 'TRUNG LẬP'} "
            f"({news_strength}) | Score: {composite_score:+.2f} | "
            f"Trend: {trend_str} | "
            f"Bullish: {total_bull} vs Bearish: {total_bear} | "
            f"Nguồn: FH({finnhub_score:+.2f}) AV({av_score:+.2f}) MA({maux_score:+.2f})"
            + (" ⚠️ MÂUTHUẪN" if contradiction else "")
        )

        result = NewsAnalysisResult(
            sentiment_score=round(composite_score, 3),
            direction=direction,
            confidence=confidence,
            news_count=total_n,
            bullish_signals=total_bull,
            bearish_signals=total_bear,
            top_headlines=all_lines,
            summary=summary,
            source_scores=source_scores,
            blackout_active=False,
            blackout_reason="",
            news_strength=news_strength,
            sentiment_trend=sentiment_trend,
            contradiction=contradiction,
            active_sources=active_sources,
            article_details=all_article_details,
        )

        self._update_cache(result)
        self.logger.info(
            f"Tin tức: {direction} | Score: {composite_score:+.3f} | "
            f"Strength: {news_strength} | Confidence: {confidence} | "
            f"Trend: {sentiment_trend} | Nguồn: {active_sources}/3 | "
            f"Contradiction: {contradiction}"
        )
        return result

    # ─── NGUỒN 1: FINNHUB ────────────────────────────────────────────────────

    def _analyze_finnhub(self):
        """
        Lấy tin từ Finnhub, phân tích bằng keyword matching với time-decay.
        Tiêu đề (2×) > nội dung (1×) trong tính điểm.
        """
        if "YOUR" in self.finnhub_key:
            return self._mock_finnhub()

        articles = []
        headers  = {"X-Finnhub-Token": self.finnhub_key}
        cutoff   = datetime.now(timezone.utc) - timedelta(hours=self.max_age_h)
        now      = datetime.now(timezone.utc)

        categories = [self.finnhub_cat]
        if self.finnhub_cat == "forex":
            categories.append("general")

        for category in categories:
            try:
                resp = requests.get(
                    f"{self.FINNHUB_BASE}/news",
                    params={"category": category},
                    headers=headers, timeout=8
                )
                if resp.status_code == 200:
                    for art in resp.json()[:self.news_count]:
                        ts = art.get("datetime", 0)
                        try:
                            art_time = datetime.fromtimestamp(ts, tz=timezone.utc)
                            if art_time >= cutoff:
                                art["_pub_dt"] = art_time
                                articles.append(art)
                        except Exception:
                            pass
                time.sleep(0.3)
            except Exception as e:
                self.logger.warning(f"Finnhub lỗi ({category}): {e}")

        if not articles:
            return 0.0, 0, 0, 0, [], []

        bull, bear = 0, 0
        headlines   = []
        weighted_scores = []
        art_details = []

        for art in articles:
            pub_dt  = art.get("_pub_dt", now)
            tw      = self._time_weight((now - pub_dt).total_seconds() / 3600)

            headline = (art.get("headline", "") or "").lower()
            summary  = (art.get("summary",  "") or "").lower()

            s = 0.0
            matched_kw = []
            for kw in self.kw_bullish:
                if self._kw_match(kw, headline):
                    s += 2; bull += 1; matched_kw.append(kw)
                elif self._kw_match(kw, summary):
                    s += 1; matched_kw.append(kw)
            for kw in self.kw_bearish:
                if self._kw_match(kw, headline):
                    s -= 2; bear += 1; matched_kw.append(f"-{kw}")
                elif self._kw_match(kw, summary):
                    s -= 1; matched_kw.append(f"-{kw}")

            # Chuẩn hoá về [-1, +1] tạm thời theo số keyword
            total_kw = len(self.kw_bullish) + len(self.kw_bearish)
            norm_s = max(-1.0, min(1.0, s / max(total_kw * 0.1, 1)))
            # Chỉ tính điểm bài có keyword match — tránh bài s=0 pha loãng
            if s != 0:
                weighted_scores.append(norm_s * tw)
                raw_summary = self._strip_html((art.get("summary", "") or "").strip())
                art_details.append({
                    "source": "Finnhub",
                    "title": (art.get("headline", "") or "").strip(),
                    "url": art.get("url", ""),
                    "published_at": pub_dt.isoformat() if hasattr(pub_dt, 'isoformat') else "",
                    "score": round(norm_s, 3),
                    "sentiment": "bullish" if s > 0 else "bearish",
                    "keywords": matched_kw[:5],
                    "summary": raw_summary[:220] + ("…" if len(raw_summary) > 220 else ""),
                })

            if abs(s) >= 1 and len(headlines) < 3:
                icon = "🟢" if s > 0 else "🔴"
                h = art.get("headline", "").strip()[:100]
                if h:
                    headlines.append(f"{icon}[Finnhub] {h}")

        total_articles = len(articles)   # Chuẩn hóa theo tổng số bài, không chỉ bài match
        base_score = (bull - bear) / max(total_articles, 1) if total_articles > 0 else 0.0
        # Kết hợp base_score với weighted average
        if weighted_scores:
            td_avg = sum(weighted_scores) / len(weighted_scores)
            score  = (base_score * 0.6 + td_avg * 0.4)
        else:
            score = base_score

        score = max(-1.0, min(1.0, score))
        self.logger.debug(
            f"Finnhub: {len(articles)} tin | Score={score:+.3f} | B/B: {bull}/{bear} | "
            f"Bài khớp keyword: {len(art_details)}"
        )
        return round(score, 3), len(articles), bull, bear, headlines, art_details

    def _mock_finnhub(self):
        return 0.3, 5, 3, 1, ["🟢[Finnhub-Demo] Gold rises on safe haven demand"], []

    # ─── NGUỒN 2: ALPHA VANTAGE ───────────────────────────────────────────────

    def _analyze_alphavantage(self):
        """
        Alpha Vantage NEWS_SENTIMENT: sentiment label + relevance score + time-decay.
        Đây là nguồn tin cậy nhất (NLP model chuyên dụng).
        """
        if "YOUR" in self.av_key:
            return 0.0, 0, 0, 0, []

        # Cache riêng 120 phút để không vượt 25 calls/ngày free tier
        now_av = datetime.now(timezone.utc)
        if self._av_cache is not None and self._av_cache_time is not None:
            elapsed_av = (now_av - self._av_cache_time).total_seconds() / 60
            if elapsed_av < self._av_cache_min:
                return self._av_cache

        try:
            topics = "financial_markets,economy_macro"
            if SYMBOL == "BTCUSD":
                topics += ",blockchain"

            params_av = {
                "function": "NEWS_SENTIMENT",
                "topics":   topics,
                "limit":    self.news_count,
                "apikey":   self.av_key,
            }
            av_ticker_val = NEWS_CONFIG.get("av_ticker", "")
            if av_ticker_val:
                params_av["tickers"] = av_ticker_val   # Chỉ gửi nếu hợp lệ

            resp = requests.get(
                self.ALPHAVANTAGE_BASE,
                params=params_av,
                timeout=10
            )
            if resp.status_code != 200:
                self.logger.warning(f"AlphaVantage HTTP {resp.status_code}")
                # Cache empty để không gọi lại liên tục khi bị rate-limit
                empty = (0.0, 0, 0, 0, [], [])
                self._av_cache = empty; self._av_cache_time = now_av
                return empty

            data = resp.json()
            # Nếu AV trả về rate-limit notice, cache empty
            if "Information" in data or "Note" in data:
                note = data.get("Information", data.get("Note", ""))
                self.logger.warning(f"AlphaVantage rate-limit/Note: {note[:80]}")
                empty = (0.0, 0, 0, 0, [], [])
                self._av_cache = empty; self._av_cache_time = now_av
                return empty
            feed = data.get("feed", [])
        except Exception as e:
            self.logger.warning(f"AlphaVantage lỗi: {e}")
            empty = (0.0, 0, 0, 0, [], [])
            self._av_cache = empty; self._av_cache_time = now_av
            return empty

        cutoff = datetime.now(timezone.utc) - timedelta(hours=self.max_age_h)
        now    = datetime.now(timezone.utc)
        bull, bear, headline_list = 0, 0, []
        weighted_scores  = []
        av_article_details = []

        label_map = {
            "Bullish":          +1.0,
            "Somewhat-Bullish": +0.5,
            "Neutral":           0.0,
            "Somewhat-Bearish": -0.5,
            "Bearish":          -1.0,
        }

        for art in feed:
            time_pub = art.get("time_published", "")
            try:
                pub_dt = datetime.strptime(time_pub, "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc)
                if pub_dt < cutoff:
                    continue
                hours_ago = (now - pub_dt).total_seconds() / 3600
            except Exception:
                continue   # Bỏ qua bài có timestamp không hợp lệ

            # Time-decay weight
            tw = self._time_weight(hours_ago)

            label       = art.get("overall_sentiment_label", "Neutral")
            av_score_val= float(art.get("overall_sentiment_score", 0))
            label_score = label_map.get(label, av_score_val)

            # Relevance score cho mã tài sản
            relevance = 0.5
            for ticker_data in art.get("ticker_sentiment", []):
                av_kw_list = NEWS_CONFIG.get("av_kw", ["XAU"])
                if any(kw in ticker_data.get("ticker", "").upper() for kw in av_kw_list):
                    relevance = float(ticker_data.get("relevance_score", 0.5))
                    break

            if label_score > 0: bull += 1
            elif label_score < 0: bear += 1

            # Áp dụng cả relevance và time-decay (lưu cả score lẫn weight riêng)
            weighted_scores.append((label_score * relevance, tw))

            if label_score != 0:
                raw_summary = self._strip_html((art.get("summary", "") or "").strip())
                av_article_details.append({
                    "source": "AlphaVantage",
                    "title": (art.get("title", "") or "").strip(),
                    "url": art.get("url", ""),
                    "published_at": pub_dt.isoformat(),
                    "score": round(label_score * relevance, 3),
                    "sentiment": label,
                    "keywords": [],
                    "summary": raw_summary[:220] + ("…" if len(raw_summary) > 220 else ""),
                })

            if abs(label_score) >= 0.5 and len(headline_list) < 2:
                icon  = "🟢" if label_score > 0 else "🔴"
                title = art.get("title", "").strip()[:100]
                if title:
                    headline_list.append(f"{icon}[AV/{label}] {title}")

        if not weighted_scores:
            empty = (0.0, 0, 0, 0, [], [])
            self._av_cache = empty; self._av_cache_time = datetime.now(timezone.utc)
            return empty

        # Weighted average đúng: Σ(score × weight) / Σ(weight)
        total_tw    = sum(tw for _, tw in weighted_scores)
        raw_sum     = sum(s * tw for s, tw in weighted_scores)
        final_score = raw_sum / max(total_tw, 1e-9)
        final_score = max(-1.0, min(1.0, final_score))

        count = len(weighted_scores)
        self.logger.debug(
            f"AlphaVantage: {count} tin | Score={final_score:+.3f} | B/B: {bull}/{bear} | "
            f"Bài khớp: {len(av_article_details)}"
        )
        av_result = (round(final_score, 3), count, bull, bear, headline_list, av_article_details)
        self._av_cache      = av_result
        self._av_cache_time = datetime.now(timezone.utc)
        return av_result

    # ─── NGUỒN 3: MARKETAUX ──────────────────────────────────────────────────

    def _analyze_marketaux(self):
        """
        MarketAux API: Entity sentiment cho GOLD/USD/BTC với time-decay.
        """
        if "YOUR" in self.marketaux_key:
            return 0.0, 0, 0, 0, [], []

        # Backoff khi bị rate-limit (402/429) — tránh lãng phí quota
        if self._maux_retry_after and datetime.now(timezone.utc) < self._maux_retry_after:
            mins_left = int((self._maux_retry_after - datetime.now(timezone.utc)).total_seconds() / 60)
            self.logger.debug(f"MarketAux: rate-limited, bỏ qua ({mins_left} phút còn lại)")
            return 0.0, 0, 0, 0, [], []

        try:
            resp = requests.get(
                self.MARKETAUX_BASE,
                params={
                    "api_token":      self.marketaux_key,
                    "symbols":        NEWS_CONFIG["maux_symbol"],
                    "filter_entities":"true",
                    "language":       "en",
                    "limit":          min(self.news_count, 50),
                },
                timeout=20   # Tăng 10→20s: MarketAux API đôi khi chậm
            )
            if resp.status_code in (402, 429):
                self._maux_retry_after = datetime.now(timezone.utc) + timedelta(hours=12)
                self.logger.warning(f"MarketAux rate-limit (HTTP {resp.status_code}) — bỏ qua 12 tiếng")
                return 0.0, 0, 0, 0, [], []
            if resp.status_code != 200:
                return 0.0, 0, 0, 0, [], []
            articles = resp.json().get("data", [])
        except Exception as e:
            self.logger.warning(f"MarketAux lỗi: {e}")
            return 0.0, 0, 0, 0, [], []

        cutoff = datetime.now(timezone.utc) - timedelta(hours=self.max_age_h)
        now    = datetime.now(timezone.utc)
        bull, bear = 0, 0
        scores     = []
        headlines  = []
        maux_article_details = []

        for art in articles:
            pub_time = art.get("published_at", "")
            hours_ago = self.max_age_h
            pub_dt = None
            try:
                pub_dt  = datetime.fromisoformat(pub_time.replace("Z", "+00:00"))
                if pub_dt < cutoff:
                    continue
                hours_ago = (now - pub_dt).total_seconds() / 3600
            except Exception:
                pass

            tw = self._time_weight(hours_ago)

            art_score = 0.0
            for entity in art.get("entities", []):
                ent_symbol = entity.get("symbol", "").upper()
                ent_name   = entity.get("name",   "").upper()
                sent_score = float(entity.get("sentiment_score", 0))

                maux_kw_list = NEWS_CONFIG.get("maux_kw", ["XAU", "GOLD", "XAUUSD"])

                if ent_symbol in maux_kw_list or any(kw in ent_name for kw in maux_kw_list):
                    art_score += sent_score         # Hỗ trợ trực tiếp tài sản
                elif ent_symbol in ["USD", "DXY", "DX", "DOLLAR"]:
                    art_score -= sent_score * 0.8   # USD tăng thường đảo chiều tài sản
                elif ent_symbol in ["BONDS", "TNX", "TLT"]:
                    art_score -= sent_score * 0.5   # Lãi suất ảnh hưởng (XAUUSD)

            if art_score > 0: bull += 1
            elif art_score < 0: bear += 1

            if art_score != 0:
                scores.append(art_score * tw)
                raw_summary = self._strip_html((art.get("description", "") or art.get("snippet", "") or "").strip())
                maux_article_details.append({
                    "source": "MarketAux",
                    "title": (art.get("title", "") or "").strip(),
                    "url": art.get("url", ""),
                    "published_at": pub_dt.isoformat() if pub_dt else "",
                    "score": round(art_score, 3),
                    "sentiment": "bullish" if art_score > 0 else "bearish",
                    "keywords": [],
                    "summary": raw_summary[:220] + ("…" if len(raw_summary) > 220 else ""),
                })

            if abs(art_score) >= 0.3 and len(headlines) < 2:
                icon  = "🟢" if art_score > 0 else "🔴"
                title = art.get("title", "").strip()[:100]
                if title:
                    headlines.append(f"{icon}[MktAux] {title}")

        if not scores:
            return 0.0, 0, 0, 0, [], []

        avg_score = sum(scores) / len(scores)
        avg_score = max(-1.0, min(1.0, avg_score))
        self.logger.debug(
            f"MarketAux: {len(scores)} tin | Score={avg_score:+.3f} | "
            f"Bài khớp: {len(maux_article_details)}"
        )
        return round(avg_score, 3), len(scores), bull, bear, headlines, maux_article_details

    # ─── TIME-DECAY WEIGHTING ─────────────────────────────────────────────────

    def _strip_html(self, text: str) -> str:
        """Loại bỏ HTML tags khỏi summary text."""
        import re as _re
        clean = _re.sub(r'<[^>]+>', ' ', text)
        clean = _re.sub(r'\s+', ' ', clean).strip()
        return clean

    def _kw_match(self, kw: str, text: str) -> bool:
        """
        Word-boundary aware keyword matching để tránh false positive.
        Ví dụ: 'war' không được khớp trong 'worst', 'forward', 'reward'.
        - Từ ngắn (≤4 ký tự, không có space/hyphen): dùng \\b word boundary
        - Từ dài hoặc multi-word phrase: dùng substring match như cũ
        """
        if len(kw) <= 4 and ' ' not in kw and '-' not in kw:
            try:
                return bool(re.search(r'\b' + re.escape(kw) + r'\b', text))
            except Exception:
                return kw in text
        return kw in text

    def _time_weight(self, hours_ago: float) -> float:
        """
        Trọng số dựa trên độ tuổi của tin tức:
        < 1h  → 1.5× (tin mới nhất, quan trọng nhất)
        1-2h  → 1.2×
        2-3h  → 1.0× (bình thường)
        3-4h  → 0.7× (giảm tầm quan trọng)
        > 4h  → 0.5× (rất cũ)
        """
        if hours_ago < 1.0:   return self.td_1h
        elif hours_ago < 2.0: return self.td_2h
        elif hours_ago < 3.0: return self.td_3h
        elif hours_ago < 4.0: return self.td_4h
        else:                 return 0.5

    # ─── NEWS STRENGTH CLASSIFICATION ────────────────────────────────────────

    def _classify_strength(self, score: float) -> str:
        """
        Phân loại sức mạnh tín hiệu tin tức.
        Ngưỡng đồng bộ với min_sentiment_score=0.20 để tránh mâu thuẫn:
          direction=BUY nhưng strength=NEUTRAL khi score=0.20-0.24.
        """
        if score >= 0.60:    return "STRONG_BULLISH"
        elif score >= 0.20:  return "BULLISH"        # Đồng bộ ngưỡng direction
        elif score >= -0.19: return "NEUTRAL"
        elif score >= -0.59: return "BEARISH"        # Đồng bộ ngưỡng -direction
        else:                return "STRONG_BEARISH"

    # ─── SENTIMENT MOMENTUM ──────────────────────────────────────────────────

    def _compute_sentiment_trend(self) -> str:
        """
        Tính xu hướng tâm lý từ lịch sử 5 lần phân tích gần nhất.
        - IMPROVING:     tâm lý đang cải thiện (tăng dần)
        - STABLE:        tâm lý ổn định
        - DETERIORATING: tâm lý đang xấu đi (giảm dần)
        """
        if len(self._sentiment_history) < 3:
            return "STABLE"

        scores = [s for _, s in self._sentiment_history]
        # Lấy 3 điểm gần nhất
        recent = scores[-3:]
        first  = recent[0]
        last   = recent[-1]
        diff   = last - first

        if diff >= 0.10:    return "IMPROVING"
        elif diff <= -0.10: return "DETERIORATING"
        else:               return "STABLE"

    # ─── CONTRADICTION DETECTION ─────────────────────────────────────────────

    def _detect_contradiction(self, fn_score: float, av_score: float, mx_score: float,
                               fn_n: int, av_n: int, mx_n: int) -> bool:
        """
        Phát hiện mâu thuẫn khi các nguồn đưa ra tín hiệu trái ngược nhau.
        Chỉ so sánh các nguồn có dữ liệu (n > 0).
        """
        active_scores = []
        if fn_n > 0: active_scores.append(fn_score)
        if av_n > 0: active_scores.append(av_score)
        if mx_n > 0: active_scores.append(mx_score)

        if len(active_scores) < 2:
            return False

        max_diff = max(active_scores) - min(active_scores)
        is_contradiction = max_diff >= self.contradiction_thresh

        # Đặc biệt: nếu một nguồn nói BUY và nguồn khác nói SELL rõ ràng
        has_bull = any(s >= 0.2 for s in active_scores)
        has_bear = any(s <= -0.2 for s in active_scores)
        strong_contradiction = has_bull and has_bear and max_diff >= 0.4

        return is_contradiction or strong_contradiction

    # ─── TÍNH ĐỘ TIN CẬY ─────────────────────────────────────────────────────

    def _calc_confidence(self, score: float, active_sources: int,
                         contradiction: bool, trend: str) -> str:
        """
        Tính confidence kết hợp nhiều yếu tố.
        """
        # Base confidence theo score strength và số nguồn
        if active_sources >= 2 and abs(score) >= 0.5:
            base = "HIGH"
        elif active_sources >= 1 and abs(score) >= 0.25:
            base = "MEDIUM"
        else:
            base = "LOW"

        # Hạ confidence nếu có mâu thuẫn
        if contradiction:
            if base == "HIGH":   base = "MEDIUM"
            elif base == "MEDIUM": base = "LOW"

        # Nâng confidence nếu trend xác nhận
        if trend == "IMPROVING"    and score > 0 and base == "MEDIUM": base = "HIGH"
        if trend == "DETERIORATING" and score < 0 and base == "MEDIUM": base = "HIGH"

        return base

    # ─── LỊCH KINH TẾ (ForexFactory XML) ─────────────────────────────────────

    def _check_economic_calendar(self) -> Tuple[bool, str]:
        """
        Kiểm tra sự kiện kinh tế High Impact sắp xảy ra.
        Trả về: (is_blackout: bool, reason: str)
        """
        if not CALENDAR_CONFIG.get("enabled", False):
            return False, ""

        now = datetime.now(timezone.utc)
        if (self._calendar_fetched is None or
                (now - self._calendar_fetched).total_seconds() > 3600):
            self._fetch_calendar()
            self._calendar_fetched = now

        if not self._calendar_events:
            return False, ""

        blackout_before = timedelta(minutes=self.blackout_before)
        blackout_after  = timedelta(minutes=self.blackout_after)

        for event in self._calendar_events:
            event_time = event.get("time")
            event_name = event.get("name", "")
            impact     = event.get("impact", "").lower()

            if event_time is None or "high" not in impact:
                continue

            time_to_event = event_time - now

            if timedelta(0) < time_to_event <= blackout_before:
                reason = (
                    f"⚠️ BLACKOUT: Sự kiện lớn '{event_name}' sắp diễn ra "
                    f"sau {int(time_to_event.total_seconds()/60)} phút. "
                    f"Không vào lệnh để tránh biến động bất ngờ."
                )
                self.logger.warning(reason)
                return True, reason

            time_since_event = now - event_time
            if timedelta(0) < time_since_event <= blackout_after:
                reason = (
                    f"⚠️ BLACKOUT: Sự kiện '{event_name}' vừa xảy ra "
                    f"{int(time_since_event.total_seconds()/60)} phút trước. "
                    f"Chờ thị trường ổn định."
                )
                self.logger.warning(reason)
                return True, reason

        return False, ""

    def _fetch_calendar(self):
        """Tải lịch kinh tế từ ForexFactory RSS XML."""
        url = CALENDAR_CONFIG.get("forexfactory_rss", "")
        if not url:
            return

        try:
            resp = requests.get(url, timeout=10, headers={
                "User-Agent": "Mozilla/5.0 (compatible; TradingBot/3.0)"
            })
            if resp.status_code != 200:
                return

            root   = ET.fromstring(resp.content)
            events = []
            high_events = [e.lower() for e in CALENDAR_CONFIG.get("high_impact_events", [])]

            for item in root.findall(".//event"):
                try:
                    title  = item.findtext("title", "").strip()
                    impact = item.findtext("impact", "").strip()
                    date_s = item.findtext("date",   "")
                    time_s = item.findtext("time",   "")

                    if date_s and time_s and time_s not in ["", "All Day", "Tentative"]:
                        dt_str   = f"{date_s} {time_s}"
                        event_dt = datetime.strptime(dt_str, "%m-%d-%Y %I:%M%p")
                        # ForexFactory dùng Eastern Time: EST=UTC-5 (Nov–Mar), EDT=UTC-4 (Mar–Nov)
                        # Ước tính DST: tháng 3-11 ≈ EDT (UTC-4), còn lại EST (UTC-5)
                        month = event_dt.month
                        utc_offset = 4 if 3 <= month <= 11 else 5
                        event_dt_utc = event_dt.replace(tzinfo=timezone.utc) + timedelta(hours=utc_offset)
                        events.append({
                            "name":   title,
                            "impact": impact,
                            "time":   event_dt_utc,
                        })
                except Exception:
                    continue

            self._calendar_events = events
            self.logger.info(f"Đã tải {len(events)} sự kiện từ ForexFactory.")

        except Exception as e:
            self.logger.warning(f"Không tải được lịch kinh tế: {e}")

    # ─── TIỆN ÍCH ────────────────────────────────────────────────────────────

    def _is_cache_valid(self) -> bool:
        if self._cache is None or self._cache_time is None:
            return False
        elapsed = (datetime.now(timezone.utc) - self._cache_time).total_seconds() / 60
        return elapsed < self.cache_min

    def _update_cache(self, result: NewsAnalysisResult):
        self._cache      = result
        self._cache_time = datetime.now(timezone.utc)
        self._save_state(result)

    def _save_state(self, result: NewsAnalysisResult):
        """Lưu kết quả phân tích mới nhất ra file JSON để API dashboard đọc."""
        try:
            state_dir  = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
            os.makedirs(state_dir, exist_ok=True)
            state_file = os.path.join(state_dir, f"news_{SYMBOL}.json")
            import json
            state = {
                "symbol":          SYMBOL,
                "timestamp":       result.timestamp.isoformat(),
                "sentiment_score": result.sentiment_score,
                "direction":       result.direction,
                "news_strength":   result.news_strength,
                "confidence":      result.confidence,
                "sentiment_trend": result.sentiment_trend,
                "contradiction":   result.contradiction,
                "active_sources":  result.active_sources,
                "news_count":      result.news_count,
                "bullish_signals": result.bullish_signals,
                "bearish_signals": result.bearish_signals,
                "source_scores":   result.source_scores,
                "top_headlines":   result.top_headlines,
                "summary":         result.summary,
                "blackout_active": result.blackout_active,
                "blackout_reason": result.blackout_reason,
                "article_details": result.article_details,
            }
            with open(state_file, "w", encoding="utf-8") as f:
                json.dump(state, f, ensure_ascii=False, indent=2)
        except Exception as e:
            self.logger.debug(f"_save_state lỗi: {e}")

    def _create_neutral_result(self, reason: str, blackout=False) -> NewsAnalysisResult:
        return NewsAnalysisResult(
            sentiment_score=0.0,
            direction="NEUTRAL",
            confidence="LOW",
            news_count=0,
            bullish_signals=0,
            bearish_signals=0,
            top_headlines=[],
            summary=f"NEUTRAL - {reason}",
            source_scores={},
            blackout_active=blackout,
            blackout_reason=reason if blackout else "",
            news_strength="NEUTRAL",
            sentiment_trend="STABLE",
            contradiction=False,
            active_sources=0,
        )
