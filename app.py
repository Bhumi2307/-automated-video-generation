
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from werkzeug.utils import secure_filename
import os
from pathlib import Path
from video_generator import VideoGenerator, VideoGeneratorConfig
import logging
from datetime import datetime

# Initialize Flask app
app = Flask(__name__)
CORS(app)

# Configuration
UPLOAD_FOLDER = 'uploads'
OUTPUT_FOLDER = 'generated_videos'
ALLOWED_EXTENSIONS = {'txt'}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_FILE_SIZE

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.now().isoformat()
    }), 200


@app.route('/api/generate', methods=['POST'])
def generate_video():
    """
    Generate video from uploaded text file
    
    Expected form data:
    - file: Text file containing script
    - slide_duration: (optional) Duration per slide in seconds
    - resolution: (optional) Resolution as "WIDTHxHEIGHT"
    - font_size: (optional) Font size in pixels
    """
    try:
        # Validate file presence
        if 'file' not in request.files:
            return jsonify({"error": "No file provided"}), 400
        
        file = request.files['file']
        
        if file.filename == '':
            return jsonify({"error": "No file selected"}), 400
        
        if not allowed_file(file.filename):
            return jsonify({"error": "File must be .txt"}), 400
        
        # Save uploaded file
        filename = secure_filename(file.filename)
        input_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(input_path)
        
        # Load configuration
        config = VideoGeneratorConfig()
        
        # Override with request parameters
        if 'slide_duration' in request.form:
            config.set("slide_duration", float(request.form['slide_duration']))
        
        if 'resolution' in request.form:
            try:
                w, h = map(int, request.form['resolution'].split('x'))
                config.set("resolution", (w, h))
            except:
                return jsonify({"error": "Invalid resolution format"}), 400
        
        if 'font_size' in request.form:
            config.set("font_size", int(request.form['font_size']))
        
        # Generate video
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_filename = f"video_{timestamp}.mp4"
        output_path = os.path.join(OUTPUT_FOLDER, output_filename)
        
        logger.info(f"Generating video: {output_path}")
        
        generator = VideoGenerator(config)
        generator.generate_from_file(input_path, output_path)
        
        return jsonify({
            "status": "success",
            "video_file": output_filename,
            "output_path": output_path,
            "download_url": f"/api/download/{output_filename}"
        }), 201
    
    except Exception as e:
        logger.error(f"Video generation failed: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/download/<filename>', methods=['GET'])
def download_video(filename):
    """Download generated video file"""
    try:
        filepath = os.path.join(OUTPUT_FOLDER, secure_filename(filename))
        
        if not Path(filepath).exists():
            return jsonify({"error": "File not found"}), 404
        
        return send_file(
            filepath,
            as_attachment=True,
            download_name=filename,
            mimetype='video/mp4'
        )
    
    except Exception as e:
        logger.error(f"Download failed: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/config', methods=['GET'])
def get_default_config():
    """Get default configuration"""
    config = VideoGeneratorConfig()
    return jsonify(config.config), 200


@app.route('/api/generate/text', methods=['POST'])
def generate_from_text():
    """
    Generate video from raw text content
    
    Expected JSON:
    {
        "text": "Your script here...",
        "slide_duration": 2.8,
        "resolution": "1280x720",
        "font_size": 52
    }
    """
    try:
        data = request.get_json()
        
        if not data or 'text' not in data:
            return jsonify({"error": "No text provided"}), 400
        
        text = data['text'].strip()
        if not text:
            return jsonify({"error": "Text cannot be empty"}), 400
        
        # Load configuration
        config = VideoGeneratorConfig()
        
        # Override with request parameters
        if 'slide_duration' in data:
            config.set("slide_duration", float(data['slide_duration']))
        
        if 'resolution' in data:
            try:
                w, h = map(int, data['resolution'].split('x'))
                config.set("resolution", (w, h))
            except:
                return jsonify({"error": "Invalid resolution format"}), 400
        
        if 'font_size' in data:
            config.set("font_size", int(data['font_size']))
        
        # Generate video
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_filename = f"video_{timestamp}.mp4"
        output_path = os.path.join(OUTPUT_FOLDER, output_filename)
        
        logger.info(f"Generating video from text: {output_path}")
        
        generator = VideoGenerator(config)
        generator.generate_from_text(text, output_path)
        
        return jsonify({
            "status": "success",
            "video_file": output_filename,
            "output_path": output_path,
            "download_url": f"/api/download/{output_filename}"
        }), 201
    
    except Exception as e:
        logger.error(f"Video generation failed: {e}")
        return jsonify({"error": str(e)}), 500


@app.errorhandler(404)
def not_found(error):
    """Handle 404 errors"""
    return jsonify({"error": "Endpoint not found"}), 404


@app.errorhandler(500)
def internal_error(error):
    """Handle 500 errors"""
    return jsonify({"error": "Internal server error"}), 500


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5001)