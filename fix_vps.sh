#!/bin/bash
echo "Cài đặt thư viện Python..."
pip3 install fastapi uvicorn pandas requests metaapi-cloud-sdk --break-system-packages

echo "Khởi động lại dịch vụ API..."
systemctl daemon-reload
systemctl enable mt5bot-api
systemctl restart mt5bot-api

echo "Kiểm tra trạng thái..."
systemctl status mt5bot-api
