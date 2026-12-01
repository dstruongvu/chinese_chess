cd network/node
npm install
cd ../..

cd chinese_chess
python3 -m venv .venv
source .venv/bin/activate
pip install kivy websockets pyinstaller

# Build local android
buildozer debug apk
apt devices
apt install -r bin/...apk


# local run Mac
python main.py

# Download the standalone Node.js v22+ binary from Node.js Downloads:

pyinstaller --noconfirm --windowed --name "Xiangqi" \
  --add-data "assets:assets" \
  --add-data "network/node:network/node" \
  --add-data "network/web/src/shared/protocol.js:network/web/src/shared" \
  --add-binary "node_bin/node:node_bin" \
  main.py

open dist/Xiangqi.app


pyinstaller --noconfirm --windowed --onedir --name "Xiangqi" `
  --add-data "assets;assets" `
  --add-data "network/node;network/node" `
  --add-data "network/web/src/shared/protocol.js;network/web/src/shared" `
  --add-binary "node_bin/node.exe;node_bin" `
  main.py


dist\Xiangqi\Xiangqi.exe

git tag v0.1.0a
git push origin v0.1.0a



