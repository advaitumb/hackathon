import os
from flask import Flask, render_template, request

app = Flask(__name__)

# Final path on C Drive
SAVE_PATH = r"C:\ai_test\static"

# Ensure the folders exist
if not os.path.exists(SAVE_PATH):
    os.makedirs(SAVE_PATH)

@app.route('/')
def index():
    # Identify the most recent video file in the static folder
    files = [f for f in os.listdir(SAVE_PATH) if f.endswith(('.mp4', '.webm', '.ogg'))]
    # Sort by creation time to get the newest upload
    files.sort(key=lambda x: os.path.getmtime(os.path.join(SAVE_PATH, x)))
    video_to_play = files[-1] if files else None
    return render_template('dummy.html', video_to_play=video_to_play)

@app.route('/upload', methods=['POST'])
def upload_video():
    if 'video_file' not in request.files:
        return "No file selected", 400
    
    file = request.files['video_file']
    if file.filename == '':
        return "No filename", 400

    file_path = os.path.join(SAVE_PATH, file.filename)
    file.save(file_path)
    
    # Redirect back to home to see the new video
    return f'''
    <h1>Upload Successful!</h1>
    <p>Saved to: {file_path}</p>
    <a href="/">Go back to Scanner Page</a>
    '''

if __name__ == '__main__':
    # Must match the port defined in your Dev Tunnel
    app.run(host='0.0.0.0', port=5001, debug=True)