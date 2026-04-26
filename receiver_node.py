import os, requests, subprocess, time
from datetime import datetime
from cryptography.fernet import Fernet

# --- CONFIGURATION ---
TUNNEL_URL = "https://kwgzkpt3-5000.inc1.devtunnels.ms/" 
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MASTER_DIR = os.path.join(BASE_DIR, "final_stream")
MASTER_VIDEO = os.path.join(MASTER_DIR, "ShieldStream_LIVE_Master.mp4")

if not os.path.exists(MASTER_DIR): os.makedirs(MASTER_DIR)

def run_receiver():
    ffmpeg_exe = os.path.join(BASE_DIR, "ffmpeg.exe")
    print("--- SHIELDSTREAM MASTER AGGREGATOR ---")
    
    try:
        vault_files = requests.get(f"{TUNNEL_URL}/list_files", timeout=10).json()
    except:
        print("❌ Sender offline."); return

    if not vault_files:
        print("📭 No new segments."); return

    current_segments = []
    
    for filename in sorted(vault_files):
        # Clean ID: removes .dat AND .mp4 to prevent double extensions
        chunk_id = filename.replace(".dat", "").replace(".mp4", "")
        print(f"📥 Fetching & Decrypting: {chunk_id}")
        
        try:
            enc_data = requests.get(f"{TUNNEL_URL}/fetch_vault/{filename}").content
            # Check if key needs .mp4 or not based on your Sender's naming
            key_data = requests.get(f"{TUNNEL_URL}/fetch_keys/{chunk_id}.mp4.key").content
        except:
            print(f"⚠️ Skipping {chunk_id}: Key or Data not found."); continue
        
        decrypted = Fernet(key_data).decrypt(enc_data)
        
        # Use clean names in the final_stream folder
        tmp_ts = os.path.join(MASTER_DIR, f"{chunk_id}.ts")
        tmp_mp4 = os.path.join(MASTER_DIR, f"dec_{chunk_id}.mp4")
        
        with open(tmp_mp4, "wb") as f: f.write(decrypted)

        # Convert to TS
        print(f"🔄 Converting {chunk_id} to Stream Format...")
        subprocess.run([
            ffmpeg_exe, "-i", tmp_mp4, 
            "-c:v", "libx264", "-preset", "ultrafast", 
            "-c:a", "aac", "-f", "mpegts", "-y", tmp_ts
        ], capture_output=True)
        
        if os.path.exists(tmp_ts):
            current_segments.append(tmp_ts)
        
        if os.path.exists(tmp_mp4): os.remove(tmp_mp4)

    if not current_segments:
        print("❌ No TS segments were created. Check FFmpeg."); return

    # 2. MASTER APPEND LOGIC
    if os.path.exists(MASTER_VIDEO):
        print("🔗 Appending to existing Master...")
        old_master_ts = os.path.join(MASTER_DIR, "prev_master.ts")
        subprocess.run([ffmpeg_exe, "-i", MASTER_VIDEO, "-c", "copy", "-f", "mpegts", "-y", old_master_ts], capture_output=True)
        current_segments.insert(0, old_master_ts)

    # 3. CREATE CONCAT LIST WITH FORWARD SLASHES (FFmpeg requirement)
    concat_file = os.path.join(MASTER_DIR, "join_list.txt")
    with open(concat_file, "w") as f:
        for ts in current_segments:
            # Important: FFmpeg concat needs / even on Windows
            safe_path = ts.replace("\\", "/")
            f.write(f"file '{safe_path}'\n")

    # 4. FINAL ASSEMBLY
    print("🎬 Finalizing Master Stream...")
    # Safe 0 is required for absolute paths
    merge_cmd = [ffmpeg_exe, "-f", "concat", "-safe", "0", "-i", concat_file, "-c", "copy", "-y", MASTER_VIDEO]
    result = subprocess.run(merge_cmd, capture_output=True, text=True)

    if result.returncode != 0:
        print("❌ FFMPEG MERGE ERROR:")
        print(result.stderr)
    else:
        print(f"✅ DONE! Master video updated: {MASTER_VIDEO}")

    # 5. CLEANUP
    for ts in current_segments:
        if os.path.exists(ts): os.remove(ts)
    if os.path.exists(concat_file): os.remove(concat_file)

if __name__ == "__main__":
    run_receiver()