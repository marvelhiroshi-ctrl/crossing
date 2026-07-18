from flask import Flask, request, jsonify
import threading
import time
import os

app = Flask(__name__)

traffic_status = "RED"
countdown = 0
is_busy = False

# cycle_id بيتغير كل مرة يحصل فيها تغيير يدوي، عشان أي عداد
# تلقائي شغال من قبل يوقف نفسه لوحده لو المستخدم غيّر الحالة يدوي
cycle_id = 0
state_lock = threading.Lock()


# ==========================
# محرك العداد التلقائي — بيلف للأبد لوحده زي إشارة مرور حقيقية
# ==========================
def auto_cycle(my_cycle_id):
    global traffic_status, countdown, is_busy

    stages = [
        ("GREEN", 10),
        ("YELLOW", 3),
        ("RED", 20),
    ]

    while True:
        with state_lock:
            if cycle_id != my_cycle_id:
                return  # حد غيّر الحالة يدوي، فالدورة القديمة دي توقفت

        for color, duration in stages:
            with state_lock:
                if cycle_id != my_cycle_id:
                    return
            print(f"🚦 تغيّر اللون إلى: {color}")

            for remaining in range(duration, 0, -1):
                with state_lock:
                    if cycle_id != my_cycle_id:
                        return
                    traffic_status = color
                    countdown = remaining
                    is_busy = True
                time.sleep(1)


def start_auto_cycle():
    global cycle_id, is_busy
    with state_lock:
        cycle_id += 1
        my_id = cycle_id
        is_busy = True
    threading.Thread(target=auto_cycle, args=(my_id,), daemon=True).start()


# ==========================
# Smart Traffic UI
# ==========================
@app.route("/")
def home():
    return """
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>VISTA Smart Traffic</title>
<style>
body{
  background:#edf2f7;
  font-family:Arial;
  text-align:center;
}
h1{ margin-top:20px; font-size:40px; }
h2{ color:#333; }
.traffic{
  width:180px;
  background:#222;
  padding:20px;
  margin:auto;
  border-radius:25px;
  box-shadow:0px 0px 25px gray;
}
.light{
  width:110px;
  height:110px;
  margin:18px auto;
  border-radius:50%;
  border:5px solid #666;
  background:#333;
  transition:0.3s;
}
.light.on-red{ background:#ff0000; box-shadow:0 0 40px red; }
.light.on-yellow{ background:#ffd000; box-shadow:0 0 40px gold; }
.light.on-green{ background:#00ff00; box-shadow:0 0 40px lime; }

.button{
  width:140px;
  height:50px;
  margin:10px;
  font-size:18px;
  border:none;
  border-radius:12px;
  cursor:pointer;
  color:white;
}
.countdown{
  font-size:60px;
  font-weight:bold;
  margin-top:10px;
  color:#222;
  min-height:70px;
}
.footer{ margin-top:40px; font-size:20px; }
</style>
</head>
<body>

<h1>🚦 VISTA Smart Traffic Control</h1>

<div class="traffic">
  <div class="light" id="redLight"></div>
  <div class="light" id="yellowLight"></div>
  <div class="light" id="greenLight"></div>
</div>

<div class="countdown" id="countdown"></div>

<br>

<button class="button" style="background:red;" onclick="setColor('RED')">RED</button>
<button class="button" style="background:orange;" onclick="setColor('YELLOW')">YELLOW</button>
<button class="button" style="background:green;" onclick="setColor('GREEN')">GREEN</button>

<div class="footer">
  <h2>Current Status : <b id="statusText">RED</b></h2>
</div>

<script>
async function setColor(color) {
  try { await fetch('/set?color=' + color); } catch (e) {}
}

async function pollState() {
  try {
    const res = await fetch('/state');
    const data = await res.json();
    render(data);
  } catch (e) {}
}

async function autoStart() {
  try { await fetch('/start'); } catch (e) {}
}

function render(data) {
  document.getElementById('redLight').className = 'light' + (data.status === 'RED' ? ' on-red' : '');
  document.getElementById('yellowLight').className = 'light' + (data.status === 'YELLOW' ? ' on-yellow' : '');
  document.getElementById('greenLight').className = 'light' + (data.status === 'GREEN' ? ' on-green' : '');
  document.getElementById('statusText').innerText = data.status;
  document.getElementById('countdown').innerText = data.countdown > 0 ? data.countdown : '';
}

autoStart();
pollState();
setInterval(pollState, 1000);
</script>

</body>
</html>
"""


@app.route("/start")
def start_endpoint():
    global is_busy
    with state_lock:
        currently_busy = is_busy
    if currently_busy:
        return jsonify({"ok": False, "message": "في دورة شغالة بالفعل"})
    start_auto_cycle()
    print("📱 تم طلب بدء دورة الإشارة")
    return jsonify({"ok": True, "message": "بدأت دورة الإشارة"})


@app.route("/set")
def set_color():
    global traffic_status, countdown

    new_color = request.args.get("color")
    with state_lock:
        traffic_status = new_color
        countdown = 0
    print(f"🚦 تغيّر اللون إلى: {new_color} (يدوي)")
    start_auto_cycle()
    return jsonify({"ok": True, "status": traffic_status})


@app.route("/status")
def status():
    return traffic_status


@app.route("/countdown")
def countdown_endpoint():
    return str(countdown)


@app.route("/state")
def state_endpoint():
    return jsonify({"status": traffic_status, "countdown": countdown, "busy": is_busy})


# محلي بس للاختبار على جهازك؛ Render مش بينده الجزء ده، بينده gunicorn مباشرة
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5001))
    app.run(host="0.0.0.0", port=port)
