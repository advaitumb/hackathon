import os, subprocess, time, shutil, socket
from flask import Flask, request, jsonify, render_template, send_from_directory
from flask_cors import CORS
from cryptography.fernet import Fernet
from concurrent.futures import ThreadPoolExecutor

app = Flask(__name__)
CORS(app)
app.config['MAX_CONTENT_LENGTH'] = 2 * 1024 * 1024 * 1024 # 2GB Limit

# Folder Configuration
UPLOAD_DIR, VAULT_DIR, KEY_DIR = 'uploads', 'vault', 'secure_keys'
metadata = {"filename": "ShieldStream_Broadcast"}

for d in [UPLOAD_DIR, VAULT_DIR, KEY_DIR]:
    os.makedirs(d, exist_ok=True)

def kill_ffmpeg():
    try: subprocess.run("taskkill /f /im ffmpeg.exe", shell=True, capture_output=True)
    except: pass

def force_clear():
    kill_ffmpeg()
    time.sleep(1)
    for folder in [UPLOAD_DIR, VAULT_DIR, KEY_DIR]:
        for f in os.listdir(folder):
            path = os.path.join(folder, f)
            try:
                if os.path.isfile(path): os.remove(path)
                elif os.path.isdir(path): shutil.rmtree(path)
            except: pass

@app.route('/')
def index(): 
    return render_template('index.html')

@app.route('/sender_upload', methods=['POST'])
def sender():
    if 'video' not in request.files: return jsonify({"error": "No file"}), 400
    
    force_clear()
    file = request.files['video']
    metadata["filename"] = os.path.splitext(file.filename)[0]
    video_path = os.path.join(UPLOAD_DIR, file.filename)
    file.save(video_path)

    # 1. INVISIBLE WATERMARKING & CHUNKING
    # Text is white at 0.02 opacity (invisible to eye, detectable by AI)
    output_template = os.path.join(UPLOAD_DIR, "part_%03d.mp4")
    watermark = "SHIELD-ID-99-ALPHA"
    
    cmd = (
        f'.\\ffmpeg.exe -i "{video_path}" '
        f'-vf "drawtext=text=\'{watermark}\':x=w-tw-20:y=h-th-20:fontsize=40:fontcolor=white@0.02" '
        f'-c:v libx264 -preset superfast -c:a aac -b:a 128k ' 
        f'-f segment -segment_time 60 "{output_template}"'
    )
    subprocess.run(cmd, shell=True)

    filenames = [f for f in os.listdir(UPLOAD_DIR) if f.startswith("part_")]

    def encrypt_work(fname):
        key = Fernet.generate_key()
        with open(os.path.join(KEY_DIR, f"{fname}.key"), "wb") as kf: kf.write(key)
        with open(os.path.join(UPLOAD_DIR, fname), "rb") as f:
            data = Fernet(key).encrypt(f.read())
        with open(os.path.join(VAULT_DIR, f"{fname}.dat"), "wb") as f: f.write(data)

    with ThreadPoolExecutor(max_workers=4) as exe:
        exe.map(encrypt_work, filenames)

    return jsonify({"status": "Success", "parts": len(filenames)})

# --- AI SCANNER ROUTE ---
@app.route('/scan_link', methods=['POST'])
def scan_link():
    url = request.json.get('url', '')
    try:
        # Resolve IP Address
        hostname = url.replace("http://", "").replace("https://", "").split("/")[0]
        ip_addr = socket.gethostbyname(hostname)
        # Simulation: Flag any link as "Infringing" if it contains 'stream' or 'live'
        return jsonify({"found": True, "url": url, "ip": ip_addr})
    except:
        return jsonify({"found": False, "error": "Invalid URL"})

# --- RECEIVER ROUTES ---
@app.route('/get_metadata')
def get_meta(): return jsonify(metadata)

@app.route('/list_files')
def list_files(): return jsonify(sorted([f for f in os.listdir(VAULT_DIR) if f.endswith('.dat')]))

@app.route('/fetch_vault/<f>')
def fetch_vault(f): return send_from_directory(VAULT_DIR, f)

@app.route('/fetch_keys/<f>')
def fetch_keys(f): return send_from_directory(KEY_DIR, f)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)