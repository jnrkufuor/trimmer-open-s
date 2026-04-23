from flask import Flask, render_template, request, jsonify, send_file, url_for
from werkzeug.utils import secure_filename
import os
import uuid
import json
from video_processor import VideoProcessor
import threading

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['OUTPUT_FOLDER'] = 'outputs'
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024  # 500MB max
app.config['ALLOWED_EXTENSIONS'] = {'mp4', 'avi', 'mov', 'mkv'}

# Create directories
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['OUTPUT_FOLDER'], exist_ok=True)

# Initialize video processor (loads model once)
processor = VideoProcessor()

# Store job status
jobs = {}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

def process_video_task(job_id, video_path, prompt, params):
    """Background task for video processing"""
    try:
        jobs[job_id]['status'] = 'processing'
        
        output_filename = f"{job_id}_output.mp4"
        output_path = os.path.join(app.config['OUTPUT_FOLDER'], output_filename)
        
        result, segments, timestamps, scores = processor.process_video(
            video_path=video_path,
            prompt=prompt,
            output_path=output_path,
            interval=params.get('interval', 0.5),
            threshold=params.get('threshold', 0.25),
            min_duration=params.get('min_duration', 2.0)
        )
        
        if result:
            jobs[job_id]['status'] = 'completed'
            jobs[job_id]['output_file'] = output_filename
            jobs[job_id]['segments'] = segments
            jobs[job_id]['analysis'] = {
                'timestamps': timestamps,
                'scores': scores
            }
        else:
            jobs[job_id]['status'] = 'failed'
            jobs[job_id]['error'] = 'No matching segments found'
            
    except Exception as e:
        jobs[job_id]['status'] = 'failed'
        jobs[job_id]['error'] = str(e)
        print(f"Error processing video: {e}")

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/upload', methods=['POST'])
def upload_video():
    """Upload video and start processing"""
    if 'video' not in request.files:
        return jsonify({'error': 'No video file provided'}), 400
    
    file = request.files['video']
    prompt = request.form.get('prompt', '')
    
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    if not prompt:
        return jsonify({'error': 'No prompt provided'}), 400
    
    if file and allowed_file(file.filename):
        # Generate unique job ID
        job_id = str(uuid.uuid4())
        
        # Save uploaded file
        filename = secure_filename(f"{job_id}_{file.filename}")
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        # Get parameters
        params = {
            'interval': float(request.form.get('interval', 0.5)),
            'threshold': float(request.form.get('threshold', 0.25)),
            'min_duration': float(request.form.get('min_duration', 2.0))
        }
        
        # Initialize job
        jobs[job_id] = {
            'status': 'queued',
            'prompt': prompt,
            'filename': file.filename,
            'params': params
        }
        
        # Start processing in background
        thread = threading.Thread(
            target=process_video_task,
            args=(job_id, filepath, prompt, params)
        )
        thread.start()
        
        return jsonify({
            'job_id': job_id,
            'message': 'Video uploaded and processing started'
        }), 202
    
    return jsonify({'error': 'Invalid file type'}), 400

@app.route('/api/status/<job_id>', methods=['GET'])
def get_status(job_id):
    """Get job status"""
    if job_id not in jobs:
        return jsonify({'error': 'Job not found'}), 404
    
    job = jobs[job_id]
    response = {
        'job_id': job_id,
        'status': job['status'],
        'prompt': job['prompt'],
        'filename': job['filename']
    }
    
    if job['status'] == 'completed':
        response['download_url'] = url_for('download_video', job_id=job_id)
        response['segments'] = job.get('segments', [])
    elif job['status'] == 'failed':
        response['error'] = job.get('error', 'Unknown error')
    
    return jsonify(response)

@app.route('/api/download/<job_id>', methods=['GET'])
def download_video(job_id):
    """Download processed video"""
    if job_id not in jobs:
        return jsonify({'error': 'Job not found'}), 404
    
    job = jobs[job_id]
    
    if job['status'] != 'completed':
        return jsonify({'error': 'Video not ready'}), 400
    
    output_file = job.get('output_file')
    if not output_file:
        return jsonify({'error': 'Output file not found'}), 404
    
    filepath = os.path.join(app.config['OUTPUT_FOLDER'], output_file)
    
    if not os.path.exists(filepath):
        return jsonify({'error': 'File not found'}), 404
    
    return send_file(
        filepath,
        as_attachment=True,
        download_name=f"trimmed_{job['filename']}"
    )

@app.route('/api/jobs', methods=['GET'])
def list_jobs():
    """List all jobs"""
    job_list = []
    for job_id, job in jobs.items():
        job_list.append({
            'job_id': job_id,
            'status': job['status'],
            'prompt': job['prompt'],
            'filename': job['filename']
        })
    return jsonify({'jobs': job_list})

if __name__ == '__main__':
    print("Starting Flask app...")
    print("Model is loading... (this may take a minute)")
    app.run(debug=True, host='0.0.0.0', port=5000, threaded=True)