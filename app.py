"""
DeepScan AI — Deepfake Detection System
Flask Application Entry Point
"""

import os
import uuid
import mimetypes
from flask import Flask, request, jsonify, render_template, send_from_directory
from flask_cors import CORS
from werkzeug.utils import secure_filename
from detectors import ImageDetector, VideoDetector, AudioDetector

# Initialize Flask app
app = Flask(__name__, static_folder='static', template_folder='templates')
CORS(app)

# Configuration
UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50MB limit

# Allowed file extensions
ALLOWED_EXTENSIONS = {
    'image': {'png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp', 'tiff'},
    'video': {'mp4', 'avi', 'mov', 'mkv', 'wmv', 'flv', 'webm'},
    'audio': {'mp3', 'wav', 'ogg', 'flac', 'aac', 'm4a', 'wma'}
}

# Initialize detectors
image_detector = ImageDetector()
video_detector = VideoDetector()
audio_detector = AudioDetector()

# Analysis history (in-memory for demo)
analysis_history = []


def get_media_type(filename: str) -> str:
    """Determine media type from file extension."""
    ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
    for media_type, extensions in ALLOWED_EXTENSIONS.items():
        if ext in extensions:
            return media_type
    return 'unknown'


def allowed_file(filename: str) -> bool:
    """Check if the file extension is allowed."""
    ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
    all_extensions = set()
    for exts in ALLOWED_EXTENSIONS.values():
        all_extensions.update(exts)
    return ext in all_extensions


@app.route('/')
def index():
    """Serve the main page."""
    return render_template('index.html')


@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    return jsonify({
        'status': 'healthy',
        'service': 'DeepScan AI — Deepfake Detection System',
        'version': '1.0.0',
        'supported_formats': ALLOWED_EXTENSIONS
    })


@app.route('/api/analyze', methods=['POST'])
def analyze_media():
    """
    Analyze uploaded media for deepfake detection.
    Accepts multipart form data with a 'file' field.
    Returns JSON with verdict, confidence, details, and visualizations.
    """
    # Validate request
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided. Please upload a file.'}), 400

    file = request.files['file']

    if file.filename == '' or file.filename is None:
        return jsonify({'error': 'No file selected.'}), 400

    if not allowed_file(file.filename):
        return jsonify({
            'error': f'Unsupported file format. Allowed formats: '
                     f'Images: {", ".join(ALLOWED_EXTENSIONS["image"])}, '
                     f'Videos: {", ".join(ALLOWED_EXTENSIONS["video"])}, '
                     f'Audio: {", ".join(ALLOWED_EXTENSIONS["audio"])}'
        }), 400

    # Save file
    filename = secure_filename(file.filename)
    unique_name = f"{uuid.uuid4().hex}_{filename}"
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_name)
    file.save(file_path)

    try:
        # Determine media type and route to appropriate detector
        media_type = get_media_type(filename)

        if media_type == 'image':
            result = image_detector.analyze(file_path)
        elif media_type == 'video':
            result = video_detector.analyze(file_path)
        elif media_type == 'audio':
            result = audio_detector.analyze(file_path)
        else:
            return jsonify({'error': 'Could not determine media type.'}), 400

        # Add metadata
        result['filename'] = filename
        result['file_size'] = os.path.getsize(file_path)
        result['analysis_id'] = uuid.uuid4().hex[:12]

        # Store in history
        history_entry = {
            'id': result['analysis_id'],
            'filename': filename,
            'media_type': media_type,
            'verdict': result['verdict'],
            'confidence': result['confidence']
        }
        analysis_history.insert(0, history_entry)
        if len(analysis_history) > 50:
            analysis_history.pop()

        return jsonify(result)

    except Exception as e:
        return jsonify({'error': f'Analysis failed: {str(e)}'}), 500

    finally:
        # Clean up uploaded file
        try:
            os.remove(file_path)
        except OSError:
            pass


@app.route('/api/history', methods=['GET'])
def get_history():
    """Get analysis history."""
    return jsonify({'history': analysis_history})


@app.errorhandler(413)
def file_too_large(e):
    """Handle file too large error."""
    return jsonify({'error': 'File is too large. Maximum size is 50MB.'}), 413


@app.errorhandler(404)
def not_found(e):
    """Handle 404 errors."""
    return jsonify({'error': 'Resource not found.'}), 404


if __name__ == '__main__':
    print("\n" + "=" * 60)
    print("  DeepScan AI — Deepfake Detection System")
    print("  Starting server at http://localhost:5000")
    print("=" * 60 + "\n")
    app.run(host='0.0.0.0', port=5000, debug=True)
