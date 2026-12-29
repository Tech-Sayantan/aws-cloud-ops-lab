# OPS-021 - Paste the whole file in the lab's SSM shell after installing nginx and ansible-core.
# This starts two unprivileged, loopback-only processes. The learner writes fix.yml separately.
export PATH="$PATH:/usr/sbin"
bash <<'OPS021_SETUP'
{
set -eu
umask 077
cd "$HOME"
for tool in nginx ansible-playbook python3 curl; do
    command -v "$tool" >/dev/null || { echo "Missing $tool. Install the lab packages first."; exit 1; }
done
if [ -e ops021-413 ]; then
    echo "The lab folder already exists. Keeping your files. Use cd ~/ops021-413 to inspect it."
    exit 1
fi
mkdir ops021-413
cd ops021-413
cat > receiver.py <<'PYTHON'
from http.server import BaseHTTPRequestHandler, HTTPServer

class Receiver(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        if self.path != "/upload" or not (0 < length <= 12 * 1024 * 1024):
            self.send_error(400)
            return
        received = len(self.rfile.read(length))
        self.send_response(200 if received == length else 400)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(f"Received {received} bytes\n".encode())

HTTPServer(("127.0.0.1", 18081), Receiver).serve_forever()
PYTHON
cat > nginx.conf <<'NGINX'
worker_processes 1;
pid nginx.pid;
error_log error.log notice;
events { worker_connections 128; }
http {
    access_log access.log;
    client_body_temp_path body_tmp;
    proxy_temp_path proxy_tmp;
    fastcgi_temp_path fastcgi_tmp;
    scgi_temp_path scgi_tmp;
    uwsgi_temp_path uwsgi_tmp;
    server {
        listen 127.0.0.1:18080;
        location = /upload {
            client_max_body_size 1m;
            proxy_pass http://127.0.0.1:18081;
        }
    }
}
NGINX
cat > upload <<'PROBE'
#!/bin/sh
set -eu
cd "$(dirname "$0")"
case "${1:-}" in 2|10|11) ;; *) echo 'Usage: ./upload 2, ./upload 10 or ./upload 11'; exit 2 ;; esac
file="payload-$1.bin"
if [ ! -f "$file" ]; then
    dd if=/dev/zero of="$file" bs=1048576 count="$1" 2>/dev/null
fi
curl --noproxy '*' -sS --max-time 15 -H 'Expect: 100-continue' \
    -H 'Content-Type: application/octet-stream' --data-binary "@$file" \
    -w 'HTTP %{http_code}\n' http://127.0.0.1:18080/upload
PROBE
chmod 700 upload
cat > stop-lab <<'STOP'
#!/bin/sh
set -eu
cd "$(dirname "$0")"
if test -s nginx.pid; then
    master=$(cat nginx.pid)
    case "$(ps -ww -p "$master" -o command= 2>/dev/null || true)" in
        *"nginx: master"*"$PWD/"*) nginx -p "$PWD/" -c nginx.conf -e stderr -s quit ;;
        *) echo "Could not verify lab Nginx. Check nginx.pid before stopping it." ;;
    esac
fi
if test -s receiver.pid; then
    receiver=$(cat receiver.pid)
    case "$(ps -ww -p "$receiver" -o command= 2>/dev/null || true)" in
        *"$PWD/receiver.py"*) kill "$receiver" ;;
        *) echo "Receiver already stopped or PID changed." ;;
    esac
fi
STOP
chmod 700 stop-lab
nginx -p "$PWD/" -c nginx.conf -e stderr -t
nohup python3 -u "$PWD/receiver.py" </dev/null >receiver.log 2>&1 &
receiver=$!
echo "$receiver" > receiver.pid
sleep 1
kill -0 "$receiver" 2>/dev/null || { cat receiver.log; exit 1; }
if ! nginx -p "$PWD/" -c nginx.conf -e stderr; then
    kill "$receiver"
    exit 1
fi
echo 'OPS-021 ready. The upload limit is 1m.'
}
OPS021_SETUP
