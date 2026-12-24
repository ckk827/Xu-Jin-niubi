#!/usr/bin/env bash
# Soulband 云端宿主一键部署脚本（阿里云 Ubuntu 22.04 / 24.04）
# 说明：仅部署云端 HTTPS 宿主服务，不影响任何本地局域网联机功能。
set -euo pipefail

PUBLIC_IP="${1:-}"
if [ -z "$PUBLIC_IP" ]; then
  echo "用法: sudo bash setup_aliyun.sh <阿里云公网IP>"
  echo "示例: sudo bash setup_aliyun.sh 47.100.12.34"
  exit 1
fi

APP_DIR="/opt/soulband"
DEMO_DIR="$APP_DIR/soulband-demo"
TLS_DIR="$DEMO_DIR/data/tls"

echo "[1/5] 安装 Python 3 与依赖工具..."
apt-get update -y
apt-get install -y python3 python3-venv python3-pip git

echo "[2/5] 准备代码目录 ($APP_DIR)..."
if [ ! -d "$APP_DIR/.git" ]; then
  git clone https://github.com/ckk827/Xu-Jin-niubi.git "$APP_DIR"
else
  git -C "$APP_DIR" pull --ff-only
fi

echo "[3/5] 创建虚拟环境并安装无头服务端依赖..."
python3 -m venv "$APP_DIR/.venv"
"$APP_DIR/.venv/bin/pip" install --upgrade pip -i https://mirrors.aliyun.com/pypi/simple/
"$APP_DIR/.venv/bin/pip" install -r "$DEMO_DIR/requirements-server.txt" -i https://mirrors.aliyun.com/pypi/simple/

echo "[4/5] 签发包含公网 IP ($PUBLIC_IP) 的 HTTPS 证书..."
mkdir -p "$TLS_DIR"
if [ ! -f "$TLS_DIR/ca.key" ] || [ ! -f "$TLS_DIR/ca.pem" ]; then
  echo "提示：未检测到你本机的项目 CA 密钥 ($TLS_DIR/ca.key & ca.pem)。"
  echo "如果你希望现有安卓 APK 免重打包直接信任此服务器，请先用 scp 把本机的"
  echo "  soulband-demo/data/editions/user/tls/ca.key 和 ca.pem"
  echo "上传到 $TLS_DIR/ 后再重跑本脚本；本次将自动生成一套独立 CA。"
fi
cd "$DEMO_DIR"
"$APP_DIR/.venv/bin/python" prepare_tls.py --ip "$PUBLIC_IP"
# 将证书同步到默认 data/editions/user/tls 以便 prepare_tls 复用
if [ -f "$DEMO_DIR/data/tls/server.crt" ] && [ ! -f "$TLS_DIR/server.crt" ]; then
  cp -f "$DEMO_DIR/data/tls/"* "$TLS_DIR/"
fi

echo "[5/5] 创建非 root 运行用户并注册 systemd 后台常驻服务 (端口 8766)..."
id -u soulband >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin soulband
chown -R soulband:soulband "$APP_DIR"
chmod 700 "$TLS_DIR"
chmod 600 "$TLS_DIR"/*.key 2>/dev/null || true

cat >/etc/systemd/system/soulband.service <<EOF
[Unit]
Description=Soulband Dorm Companion Cloud Host
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=soulband
Group=soulband
WorkingDirectory=$DEMO_DIR
Environment=SOULBAND_EDITION=user
ExecStart=$APP_DIR/.venv/bin/uvicorn app:app --host 0.0.0.0 --port 8766 --ssl-certfile $DEMO_DIR/data/tls/server.crt --ssl-keyfile $DEMO_DIR/data/tls/server.key
Restart=always
RestartSec=3
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable soulband
systemctl restart soulband

echo ""
echo "=================================================="
echo " 宿伴云端宿主已启动！"
echo " HTTPS 地址: https://$PUBLIC_IP:8766"
echo " 请确认已在阿里云控制台防火墙放行 TCP 8766 端口。"
echo " 查看状态: systemctl status soulband"
echo " 查看日志: journalctl -u soulband -f"
echo "=================================================="
