"""
╔══════════════════════════════════════════════════════════════╗
║      MODULE: NEWS ANALYZER v2.0 - Đa nguồn tin tức          ║
╚══════════════════════════════════════════════════════════════╝

Nguồn dữ liệu:
  1. Finnhub API  — Tin tức forex/general + từ khóa tự phân tích
  2. Alpha Vantage — Tin tức có NLP sentiment score sẵn (Bullish/Bearish/Neutral)
  3. MarketAux     — Tin tức tài chính có entity sentiment (USD, XAU)
  4. ForexFactory  — Lịch kinh tế (phát hiện High Impact Events)

Thuật toán tổng hợp:
  - Mỗi nguồn đưa ra score từ -1.0 đến +1.0
  - Nhân trọng số (Finnhub 35%, AlphaVantage 40%, MarketAux 25%)
  - Nếu có tin tức lớn sắp xảy ra → BLACKOUT (không vào lệnh)
"""

import xml.etree.ElementTree as ET
import time
import requests
from datetime import datetime, timedelta, timezone
from dataclasses import dataclass, field
from typing import Optional, List, Dict
from logger import setup_logger
from config import NEWS_CONFIG, CALENDAR_CONFIG, SIGNAL_CONFIG, SYMBOL


@dataclass
class NewsAnalysisResult:
    """Kết quả phân tích tin tức tổng hợp từ đa nguồn."""
    sentiment_score: float       # Điểm tổng hợp: -1.0 đến +1.0
    direction: str               # "BUY", "SELL", "NEUTRAL"
    confidence: str              # "HIGH", "MEDIUM", "LOW"
    news_count: int
    bullish_signals: int
    bearish_signals: int
    top_headlines: List[str]
    summary: str
    source_scores: Dict[str, float]   # Score từng nguồn để debug
    blackout_active: bool        # True nếu đang trong vùng blackout sự kiện
    blackout_reason: str         # Lý do blackout
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class NewsAnalyzer:
    """
    Phân tích tâm lý thị trường từ nhiều nguồn tin tức.
    Kết hợp keyword matching + NLP scores có sẵn để tăng độ chính xác.
    """

    FINNHUB_BASE     = "https://finnhub.io/api/v1"
    ALPHAVANTAGE_BASE = "https://www.alphavantage.co/query"
    MARKETAUX_BASE   = "https://api.marketaux.com/v1/news/all"

    def __init__(self):
        self.logger = setup_logger("NewsAnalyzer")

        # API keys
        self.finnhub_key     = NEWS_CONFIG["finnhub_api_key"]
        self.av_key          = NEWS_CONFIG["alphavantage_api_key"]
        self.marketaux_key   = NEWS_CONFIG["marketaux_api_key"]

        # Từ khóa
        self.kw_bullish = [k.lower() for k in NEWS_CONFIG["keywords_bullish_gold"]]
        self.kw_bearish = [k.lower() for k in NEWS_CONFIG["keywords_bearish_gold"]]

        # Cấu hình
        self.max_age_h      = NEWS_CONFIG["news_max_age_hours"]
        self.news_count     = NEWS_CONFIG["news_count"]
        self.weights        = NEWS_CONFIG["source_weights"]
        self.cache_min      = NEWS_CONFIG["cache_minutes"]
        self.blackout_before = SIGNAL_CONFIG["news_blackout_before_min"]
        self.blackout_after  = SIGNAL_CONFIG["news_blackout_after_min"]

        # Cache
        self._cache: Optional[NewsAnalysisResult] = None
        self._cache_time: Optional[datetime] = None

        # Lịch kinh tế cache
        self._calendar_events: List[dict] = []
        self._calendar_fetched: Optional[datetime] = None

        self.logger.info("NewsAnalyzer v2.0 khởi tạo (đa nguồn: Finnhub + AlphaVantage + MarketAux).")

    # ─── PHƯƠNG THỨC CHÍNH ────────────────────────────────────────────────────

    def analyze(self) -> NewsAnalysisResult:
        """Phân tích đa nguồn và trả về kết quả tổng hợp."""
        if self._is_cache_valid():
            self.logger.info("Sử dụng cache tin tức (còn hiệu lực).")
            return self._cache

        # ── Bước A: Kiểm tra lịch kinh tế (Event Blackout) ───────────────────
        blackout, blackout_reason = self._check_economic_calendar()
        if blackout:
            result = self._create_neutral_result(blackout_reason, blackout=True)
            self._update_cache(result)
            return result

        # ── Bước B: Lấy dữ liệu từ các nguồn song song ───────────────────────
        self.logger.info("Đang lấy tin tức từ đa nguồn...")

        finnhub_score,   finnhub_n,   finnhub_bull, finnhub_bear, finnhub_lines  = self._analyze_finnhub()
        av_score,        av_n,        av_bull,       av_bear,       av_lines       = self._analyze_alphavantage()
        maux_score,      maux_n,      maux_bull,     maux_bear,     maux_lines     = self._analyze_marketaux()

        # ── Bước C: Tổng hợp có trọng số ─────────────────────────────────────
        total_n = finnhub_n + av_n + maux_n
        if total_n == 0:
            result = self._create_neutral_result("Không lấy được tin tức từ bất kỳ nguồn nào")
            self._update_cache(result)
            return result

        # Tính trọng số động: nếu nguồn nào không có dữ liệu → redistribute
        w_fn = self.weights["finnhub"]   if finnhub_n > 0 else 0
        w_av = self.weights["alphavantage"] if av_n > 0 else 0
        w_mx = self.weights["marketaux"] if maux_n > 0 else 0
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

        # ── Bước D: Xác định hướng và độ tin cậy ─────────────────────────────
        min_score = NEWS_CONFIG.get("min_sentiment_score", 0.20)
        # Sử dụng SIGNAL_CONFIG "min_sentiment_score"
        from config import SIGNAL_CONFIG as SC
        threshold = SC.get("min_sentiment_score", 0.20)

        if composite_score >= threshold:
            direction = "BUY"
        elif composite_score <= -threshold:
            direction = "SELL"
        else:
            direction = "NEUTRAL"

        # Độ tin cậy: phụ thuộc vào số nguồn có dữ liệu và độ mạnh score
        active_sources = sum(1 for n in [finnhub_n, av_n, maux_n] if n > 0)
        if active_sources >= 2 and abs(composite_score) >= 0.5:
            confidence = "HIGH"
        elif active_sources >= 1 and abs(composite_score) >= 0.25:
            confidence = "MEDIUM"
        else:
            confidence = "LOW"

        # ── Bước E: Gộp headlines nổi bật ────────────────────────────────────
        all_lines = (finnhub_lines + av_lines + maux_lines)[:5]
        total_bull = finnhub_bull + av_bull + maux_bull
        total_bear = finnhub_bear + av_bear + maux_bear

        source_scores = {
            "finnhub":      round(finnhub_score, 3),
            "alphavantage": round(av_score, 3),
            "marketaux":    round(maux_score, 3),
            "composite":    round(composite_score, 3),
        }

        summary = (
            f"Tâm lý {'BULLISH' if direction == 'BUY' else 'BEARISH' if direction == 'SELL' else 'TRUNG LẬP'} "
            f"(Score: {composite_score:+.2f}) | "
            f"Bullish: {total_bull} vs Bearish: {total_bear} signals | "
            f"Nguồn: Finnhub({finnhub_score:+.2f}), AV({av_score:+.2f}), MktAux({maux_score:+.2f})"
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
            blackout_reason=""
        )

        self._update_cache(result)
        self.logger.info(
            f"Tin tức tổng hợp: {direction} | Score: {composite_score:+.3f} | "
            f"Confidence: {confidence} | Tổng tin: {total_n} | "
            f"Nguồn active: {active_sources}/3"
        )
        return result

    # ─── NGUỒN 1: FINNHUB ────────────────────────────────────────────────────

    def _analyze_finnhub(self):
        """
        Lấy tin từ Finnhub, tự phân tích bằng keyword matching.
        Trả về: (score, count, bullish_count, bearish_count, headlines)
        """
        if "YOUR" in self.finnhub_key:
            self.logger.warning("Finnhub key chưa cấu hình. Dùng mock data.")
            return self._mock_finnhub()

        articles = []
        headers = {"X-Finnhub-Token": self.finnhub_key}
        cutoff = datetime.now(timezone.utc) - timedelta(hours=self.max_age_h)

        for category in ["forex", "general"]:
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
                                articles.append(art)
                        except Exception:
                            pass
                time.sleep(0.3)
            except Exception as e:
                self.logger.warning(f"Finnhub lỗi ({category}): {e}")

        if not articles:
            return 0.0, 0, 0, 0, []

        bull, bear = 0, 0
        headlines = []
        scores = []

        for art in articles:
            headline = (art.get("headline", "") or "").lower()
            summary  = (art.get("summary", "") or "").lower()
            s = 0
            for kw in self.kw_bullish:
                if kw in headline: s += 2; bull += 1
                if kw in summary:  s += 1
            for kw in self.kw_bearish:
                if kw in headline: s -= 2; bear += 1
                if kw in summary:  s -= 1
            scores.append(s)
            if abs(s) >= 2 and len(headlines) < 3:
                icon = "🟢" if s > 0 else "🔴"
                h = art.get("headline", "").strip()[:100]
                if h:
                    headlines.append(f"{icon}[Finnhub] {h}")

        total_sig = bull + bear
        score = (bull - bear) / max(total_sig, 1) if total_sig > 0 else 0.0
        self.logger.debug(f"Finnhub: {len(articles)} tin | Score={score:+.3f} | B/B: {bull}/{bear}")
        return round(score, 3), len(articles), bull, bear, headlines

    def _mock_finnhub(self):
        """Dữ liệu giả khi chưa có API key."""
        return 0.3, 5, 3, 1, ["🟢[Finnhub-Demo] Gold rises on safe haven demand"]

    # ─── NGUỒN 2: ALPHA VANTAGE ───────────────────────────────────────────────

    def _analyze_alphavantage(self):
        """
        Alpha Vantage NEWS_SENTIMENT endpoint:
        Trả về sentiment_label + relevance_score cho từng bài.
        Đây là nguồn tin cậy nhất vì dùng NLP model chuyên dụng.
        """
        if "YOUR" in self.av_key:
            self.logger.debug("AlphaVantage key chưa cấu hình → bỏ qua.")
            return 0.0, 0, 0, 0, []

        try:
            resp = requests.get(
                self.ALPHAVANTAGE_BASE,
                params={
                    "function": "NEWS_SENTIMENT",
                    "tickers":  "FOREX:XAUUSD",
                    "topics":   "financial_markets,economy_macro",
                    "limit":    self.news_count,
                    "apikey":   self.av_key,
                },
                timeout=10
            )
            if resp.status_code != 200:
                self.logger.warning(f"AlphaVantage HTTP {resp.status_code}")
                return 0.0, 0, 0, 0, []

            data = resp.json()
            feed = data.get("feed", [])
        except Exception as e:
            self.logger.warning(f"AlphaVantage lỗi: {e}")
            return 0.0, 0, 0, 0, []

        cutoff = datetime.now(timezone.utc) - timedelta(hours=self.max_age_h)
        bull, bear, headline_list = 0, 0, []
        weighted_scores = []

        for art in feed:
            # Kiểm tra thời gian (format: "20240101T120000")
            time_pub = art.get("time_published", "")
            try:
                pub_dt = datetime.strptime(time_pub, "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc)
                if pub_dt < cutoff:
                    continue
            except Exception:
                pass

            # Lấy overall sentiment score (-1 đến +1 theo AV)
            # AV trả về: "Bullish" / "Somewhat-Bullish" / "Neutral" / "Somewhat-Bearish" / "Bearish"
            label  = art.get("overall_sentiment_label", "Neutral")
            av_score_val = float(art.get("overall_sentiment_score", 0))

            # Chuyển label AV → score của mình
            label_map = {
                "Bullish":          +1.0,
                "Somewhat-Bullish": +0.5,
                "Neutral":           0.0,
                "Somewhat-Bearish": -0.5,
                "Bearish":          -1.0,
            }
            label_score = label_map.get(label, av_score_val)

            # Relevance (0-1) cho XAUUSD → dùng như trọng số
            relevance = 1.0
            for ticker_data in art.get("ticker_sentiment", []):
                if "XAU" in ticker_data.get("ticker", "").upper():
                    relevance = float(ticker_data.get("relevance_score", 0.5))
                    break

            if label_score > 0: bull += 1
            elif label_score < 0: bear += 1

            weighted_scores.append(label_score * relevance)

            if abs(label_score) >= 0.5 and len(headline_list) < 2:
                icon = "🟢" if label_score > 0 else "🔴"
                title = art.get("title", "").strip()[:100]
                if title:
                    headline_list.append(f"{icon}[AV/{label}] {title}")

        if not weighted_scores:
            return 0.0, 0, 0, 0, []

        final_score = sum(weighted_scores) / len(weighted_scores)
        count = len(weighted_scores)
        self.logger.debug(f"AlphaVantage: {count} tin | Score={final_score:+.3f} | B/B: {bull}/{bear}")
        return round(final_score, 3), count, bull, bear, headline_list

    # ─── NGUỒN 3: MARKETAUX ──────────────────────────────────────────────────

    def _analyze_marketaux(self):
        """
        MarketAux API: Tin tức tài chính có entity sentiment cho từng token (GOLD, USD, v.v.)
        Free plan: 100 calls/ngày.
        """
        if "YOUR" in self.marketaux_key:
            self.logger.debug("MarketAux key chưa cấu hình → bỏ qua.")
            return 0.0, 0, 0, 0, []

        try:
            resp = requests.get(
                self.MARKETAUX_BASE,
                params={
                    "api_token": self.marketaux_key,
                    "symbols":   "XAUUSD,GOLD",
                    "filter_entities": "true",
                    "language": "en",
                    "limit":    min(self.news_count, 50),
                },
                timeout=10
            )
            if resp.status_code != 200:
                return 0.0, 0, 0, 0, []

            articles = resp.json().get("data", [])
        except Exception as e:
            self.logger.warning(f"MarketAux lỗi: {e}")
            return 0.0, 0, 0, 0, []

        cutoff = datetime.now(timezone.utc) - timedelta(hours=self.max_age_h)
        bull, bear = 0, 0
        scores = []
        headlines = []

        for art in articles:
            # Kiểm tra thời gian
            pub_time = art.get("published_at", "")
            try:
                pub_dt = datetime.fromisoformat(pub_time.replace("Z", "+00:00"))
                if pub_dt < cutoff:
                    continue
            except Exception:
                pass

            # Entity sentiment: tìm sentiment cho GOLD hoặc USD
            art_score = 0.0
            for entity in art.get("entities", []):
                symbol = entity.get("symbol", "").upper()
                sentiment_score = float(entity.get("sentiment_score", 0))

                if symbol in ["XAU", "GOLD", "XAUUSD"]:
                    art_score += sentiment_score         # Trực tiếp hỗ trợ vàng
                elif symbol in ["USD", "DXY", "DX"]:
                    art_score -= sentiment_score         # USD tăng = vàng giảm

            if art_score > 0: bull += 1
            elif art_score < 0: bear += 1

            if art_score != 0:
                scores.append(art_score)

            if abs(art_score) >= 0.3 and len(headlines) < 2:
                icon = "🟢" if art_score > 0 else "🔴"
                title = art.get("title", "").strip()[:100]
                if title:
                    headlines.append(f"{icon}[MktAux] {title}")

        if not scores:
            return 0.0, 0, 0, 0, []

        avg_score = sum(scores) / len(scores)
        avg_score = max(-1.0, min(1.0, avg_score))
        self.logger.debug(f"MarketAux: {len(scores)} tin | Score={avg_score:+.3f}")
        return round(avg_score, 3), len(scores), bull, bear, headlines

    # ─── LỊCH KINH TẾ (ForexFactory XML) ─────────────────────────────────────

    def _check_economic_calendar(self):
        """
        Kiểm tra xem có sự kiện kinh tế High Impact nào sắp xảy ra không.
        Nguồn: ForexFactory XML feed (miễn phí, không cần API key).
        
        Returns: (is_blackout: bool, reason: str)
        """
        if not CALENDAR_CONFIG.get("enabled", False):
            return False, ""

        # Refresh lịch mỗi 1 giờ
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

            # Trước sự kiện
            if timedelta(0) < time_to_event <= blackout_before:
                reason = (
                    f"⚠️ BLACKOUT: Sự kiện lớn '{event_name}' sắp diễn ra "
                    f"sau {int(time_to_event.total_seconds()/60)} phút. "
                    f"Không vào lệnh để tránh tin tức bất ngờ."
                )
                self.logger.warning(reason)
                return True, reason

            # Sau sự kiện (thị trường vẫn biến động)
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
                "User-Agent": "Mozilla/5.0 (compatible; TradingBot/2.0)"
            })
            if resp.status_code != 200:
                return

            root = ET.fromstring(resp.content)
            events = []
            high_events = [e.lower() for e in CALENDAR_CONFIG.get("high_impact_events", [])]

            for item in root.findall(".//event"):
                try:
                    title  = item.findtext("title", "").strip()
                    impact = item.findtext("impact", "").strip()
                    date_s = item.findtext("date", "")
                    time_s = item.findtext("time", "")

                    # Parse thời gian (ForexFactory dùng ET timezone, convert sang UTC)
                    if date_s and time_s and time_s not in ["", "All Day", "Tentative"]:
                        dt_str = f"{date_s} {time_s}"
                        # FF sử dụng Eastern Time (UTC-5 hoặc UTC-4)
                        event_dt = datetime.strptime(dt_str, "%m-%d-%Y %I:%M%p")
                        # Chuyển ET → UTC (ước lượng UTC-5; cần xử lý DST cẩn thận nếu cần)
                        event_dt_utc = event_dt.replace(tzinfo=timezone.utc) + timedelta(hours=5)
                        events.append({
                            "name":   title,
                            "impact": impact,
                            "time":   event_dt_utc,
                        })
                except Exception:
                    continue

            self._calendar_events = events
            self.logger.info(f"Đã tải {len(events)} sự kiện từ ForexFactory calendar.")

        except Exception as e:
            self.logger.warning(f"Không tải được lịch kinh tế: {e}")

    # ─── TIỆN ÍCH ────────────────────────────────────────────────────────────

    def _is_cache_valid(self) -> bool:
        if self._cache is None or self._cache_time is None:
            return False
        elapsed = (datetime.now(timezone.utc) - self._cache_time).total_seconds() / 60
        return elapsed < self.cache_min

    def _update_cache(self, result: NewsAnalysisResult):
        self._cache = result
        self._cache_time = datetime.now(timezone.utc)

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
            blackout_reason=reason if blackout else ""
        )
