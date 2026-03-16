
#!/usr/bin/env python3
"""
Automated Explainer Video Generator
Converts structured text input into .mp4 video with narration and visuals
"""

import os
import sys
from pathlib import Path
from typing import List, Dict, Tuple, Optional
import logging
from datetime import datetime
import tempfile
import shutil
from PIL import Image, ImageDraw, ImageFont
from gtts import gTTS
from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips, ColorClip
import json

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('video_generator.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class VideoGeneratorConfig:
    """Configuration for video generation"""
    
    def __init__(self, config_file: str = "config.json"):
        """
        Initialize configuration from file or defaults
        
        Args:
            config_file: Path to configuration JSON file
        """
        self.defaults = {
            "slide_duration": 2.8,
            "resolution": (1280, 720),
            "font_size": 52,
            "font_path": None,
            "background_color": (30, 60, 120),
            "text_color": (255, 255, 255),
            "accent_color": (255, 215, 0),
            "fps": 24,
            "max_lines_per_slide": 4,
            "language": "en",
            "tts_slow": False,
            "output_format": "mp4",
            "title_font_size": 72,
            "title_text": "",
            "min_slide_duration": 2.0
        }
        
        self.config = self.defaults.copy()
        
        # Load from file if exists
        if Path(config_file).exists():
            try:
                with open(config_file, 'r') as f:
                    custom_config = json.load(f)
                    self.config.update(custom_config)
                    logger.info(f"Loaded configuration from {config_file}")
            except Exception as e:
                logger.warning(f"Failed to load config file: {e}. Using defaults.")
    
    def get(self, key: str, default=None):
        """Get configuration value"""
        return self.config.get(key, default)
    
    def set(self, key: str, value):
        """Set configuration value"""
        self.config[key] = value
    
    def __repr__(self):
        return json.dumps(self.config, indent=2)


class SceneProcessor:
    """Process and split text into scenes"""
    
    def __init__(self, max_lines_per_slide: int = 4):
        """
        Initialize scene processor
        
        Args:
            max_lines_per_slide: Maximum lines per scene
        """
        self.max_lines_per_slide = max_lines_per_slide
    
    def split_into_scenes(self, text: str) -> List[str]:
        """
        Split text into scenes based on blank lines and max lines
        
        Args:
            text: Input text to split
            
        Returns:
            List of scene texts
        """
        if not text or not text.strip():
            raise ValueError("Input text is empty")
        
        lines = [line.strip() for line in text.split('\n')]
        scenes = []
        current_scene = []
        
        for line in lines:
            if line:  # Non-empty line
                current_scene.append(line)
                
                # Create new scene if max lines reached
                if len(current_scene) >= self.max_lines_per_slide:
                    scenes.append(' '.join(current_scene))
                    current_scene = []
            else:  # Empty line - force scene break
                if current_scene:
                    scenes.append(' '.join(current_scene))
                    current_scene = []
        
        # Add remaining lines
        if current_scene:
            scenes.append(' '.join(current_scene))
        
        logger.info(f"Split text into {len(scenes)} scenes")
        return scenes
    
    @staticmethod
    def clean_text(text: str) -> str:
        """Clean and normalize text"""
        return ' '.join(text.split())


class SlideGenerator:
    """Generate slide images from text"""
    
    def __init__(self, config: VideoGeneratorConfig):
        """
        Initialize slide generator
        
        Args:
            config: VideoGeneratorConfig instance
        """
        self.config = config
        self.width, self.height = config.get("resolution")
        self.font_size = config.get("font_size")
        self.title_font_size = config.get("title_font_size")
        self.bg_color = config.get("background_color")
        self.text_color = config.get("text_color")
        self.accent_color = config.get("accent_color")
        self.font_path = config.get("font_path")
        
        # Try to load font
        self.font = self._load_font(self.font_size)
        self.title_font = self._load_font(self.title_font_size)
    
    def _load_font(self, size: int) -> ImageFont.FreeTypeFont:
        """
        Load font, fallback to default if needed
        
        Args:
            size: Font size
            
        Returns:
            ImageFont instance
        """
        if self.font_path:
            try:
                return ImageFont.truetype(self.font_path, size)
            except Exception as e:
                logger.warning(f"Failed to load font {self.font_path}: {e}. Using default.")
        
        try:
            # Try common font paths
            font_paths = [
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",  # Linux
                "C:\\Windows\\Fonts\\arial.ttf",  # Windows
                "/Library/Fonts/Arial.ttf",  # macOS
                "arial.ttf"
            ]
            
            for path in font_paths:
                if Path(path).exists():
                    return ImageFont.truetype(path, size)
        except Exception as e:
            logger.warning(f"Could not load TrueType font: {e}")
        
        return ImageFont.load_default()
    
    def _wrap_text(self, text: str, max_width: int, font: ImageFont.FreeTypeFont) -> List[str]:
        """
        Wrap text to fit within max_width
        
        Args:
            text: Text to wrap
            max_width: Maximum width in pixels
            font: Font to use
            
        Returns:
            List of wrapped lines
        """
        words = text.split()
        lines = []
        current_line = ""
        
        for word in words:
            test_line = current_line + word + " "
            try:
                line_width = font.getbbox(test_line)[2]
            except:
                line_width = len(test_line) * 20
            
            if line_width < max_width:
                current_line = test_line
            else:
                if current_line:
                    lines.append(current_line.strip())
                current_line = word + " "
        
        if current_line:
            lines.append(current_line.strip())
        
        return lines
    
    def generate_slide(self, text: str, slide_index: int, output_dir: str, is_title: bool = False) -> str:
        """
        Generate a slide image for the given text
        
        Args:
            text: Text content for slide
            slide_index: Index of slide
            output_dir: Directory to save slide
            is_title: Whether this is a title slide
            
        Returns:
            Path to generated slide image
        """
        try:
            # Create image
            img = Image.new('RGB', (self.width, self.height), color=self.bg_color)
            draw = ImageDraw.Draw(img)
            
            # Select font based on slide type
            font = self.title_font if is_title else self.font
            
            # Wrap text
            max_width = self.width - 100
            wrapped_lines = self._wrap_text(text, max_width, font)
            
            # Calculate vertical positioning
            line_height = self.title_font_size + 15 if is_title else self.font_size + 10
            total_height = len(wrapped_lines) * line_height
            y_start = (self.height - total_height) // 2
            
            # Draw lines
            y = y_start
            for line in wrapped_lines:
                try:
                    bbox = draw.textbbox((0, 0), line, font=font)
                    line_width = bbox[2] - bbox[0]
                except:
                    line_width = len(line) * (self.title_font_size // 2 if is_title else self.font_size // 2)
                
                x = (self.width - line_width) // 2
                
                draw.text((x, y), line, font=font, fill=self.text_color)
                y += line_height
            
            # Save image
            output_path = os.path.join(output_dir, f"slide_{slide_index:03d}.png")
            img.save(output_path)
            logger.info(f"Generated slide {slide_index}: {output_path}")
            return output_path
        
        except Exception as e:
            logger.error(f"Failed to generate slide {slide_index}: {e}")
            raise
    
    def generate_intro_slide(self, title: str, output_dir: str) -> str:
        """
        Generate an intro/title slide
        
        Args:
            title: Title text
            output_dir: Directory to save slide
            
        Returns:
            Path to generated slide image
        """
        return self.generate_slide(title, 0, output_dir, is_title=True)


class AudioGenerator:
    """Generate audio narration using text-to-speech"""
    
    def __init__(self, config: VideoGeneratorConfig):
        """
        Initialize audio generator
        
        Args:
            config: VideoGeneratorConfig instance
        """
        self.config = config
        self.language = config.get("language", "en")
        self.slow = config.get("tts_slow", False)
    
    def generate_narration(self, text: str, audio_index: int, output_dir: str) -> Tuple[str, float]:
        """
        Generate narration audio for given text
        
        Args:
            text: Text to narrate
            audio_index: Index of audio file
            output_dir: Directory to save audio
            
        Returns:
            Tuple of (audio_path, duration_in_seconds)
        """
        try:
            if not text or not text.strip():
                logger.warning(f"Empty text for audio {audio_index}, skipping")
                return None, 0
            
            logger.info(f"Generating narration {audio_index}: '{text[:50]}...'")
            
            # Generate speech
            tts = gTTS(
                text=text,
                lang=self.language,
                slow=self.slow,
                lang_check=True
            )
            
            # Save audio
            output_path = os.path.join(output_dir, f"audio_{audio_index:03d}.mp3")
            tts.save(output_path)
            logger.info(f"Generated audio {audio_index}: {output_path}")
            
            # Get duration
            try:
                audio_clip = AudioFileClip(output_path)
                duration = audio_clip.duration
                audio_clip.close()
            except:
                duration = len(text.split()) * 0.4  # Estimate: ~0.4 sec per word
            
            return output_path, duration
        
        except Exception as e:
            logger.error(f"TTS failed for audio {audio_index}: {e}")
            raise


class VideoComposer:
    """Compose slides and audio into final video"""
    
    def __init__(self, config: VideoGeneratorConfig):
        """
        Initialize video composer
        
        Args:
            config: VideoGeneratorConfig instance
        """
        self.config = config
        self.min_slide_duration = config.get("min_slide_duration", 2.0)
        self.fps = config.get("fps", 24)
        self.bg_color = config.get("background_color")
    
    def compose_video(self, slides: List[str], audios: List[Tuple[str, float]], output_path: str):
        """
        Compose slides and audio into final video
        
        Args:
            slides: List of slide image paths
            audios: List of (audio_path, duration) tuples
            output_path: Path to save output video
        """
        try:
            if not slides or not audios:
                raise ValueError("No slides or audio files provided")
            
            if len(slides) != len(audios):
                raise ValueError(f"Mismatch: {len(slides)} slides vs {len(audios)} audio files")
            
            logger.info(f"Composing video with {len(slides)} slides")
            
            clips = []
            
            for i, (slide_path, (audio_path, audio_duration)) in enumerate(zip(slides, audios)):
                try:
                    # Load slide
                    image_clip = ImageClip(slide_path)
                    
                    # Determine slide duration
                    slide_duration = max(self.min_slide_duration, audio_duration)
                    image_clip = image_clip.set_duration(slide_duration)
                    
                    # Add audio if available
                    if audio_path and Path(audio_path).exists():
                        audio_clip = AudioFileClip(audio_path)
                        image_clip = image_clip.set_audio(audio_clip)
                    
                    clips.append(image_clip)
                    logger.info(f"Added clip {i}: duration {slide_duration:.2f}s")
                
                except Exception as e:
                    logger.error(f"Failed to create clip {i}: {e}")
                    raise
            
            # Concatenate clips
            logger.info("Concatenating clips...")
            final_video = concatenate_videoclips(clips, method="compose")
            
            # Write video file
            logger.info(f"Writing video to {output_path}...")
            final_video.write_videofile(
                output_path,
                fps=self.fps,
                codec='libx264',
                audio_codec='aac',
                verbose=False,
                logger=None
            )
            
            logger.info(f"Video successfully created: {output_path}")
            return output_path
        
        except Exception as e:
            logger.error(f"Video composition failed: {e}")
            raise


class VideoGenerator:
    """Main video generation orchestrator"""
    
    def __init__(self, config: Optional[VideoGeneratorConfig] = None):
        """
        Initialize video generator
        
        Args:
            config: VideoGeneratorConfig instance (uses defaults if None)
        """
        self.config = config or VideoGeneratorConfig()
        self.scene_processor = SceneProcessor(self.config.get("max_lines_per_slide", 4))
        self.slide_generator = SlideGenerator(self.config)
        self.audio_generator = AudioGenerator(self.config)
        self.video_composer = VideoComposer(self.config)
    
    def generate_from_file(self, input_file: str, output_file: str) -> str:
        """
        Generate video from input text file
        
        Args:
            input_file: Path to input text file
            output_file: Path to output video file
            
        Returns:
            Path to generated video file
        """
        try:
            # Validate input file
            if not Path(input_file).exists():
                raise FileNotFoundError(f"Input file not found: {input_file}")
            
            # Read input
            logger.info(f"Reading input from {input_file}")
            with open(input_file, 'r', encoding='utf-8') as f:
                text = f.read()
            
            return self.generate_from_text(text, output_file)
        
        except Exception as e:
            logger.error(f"Failed to generate video: {e}")
            raise
    
    def generate_from_text(self, text: str, output_file: str) -> str:
        """
        Generate video from text content
        
        Args:
            text: Input text content
            output_file: Path to output video file
            
        Returns:
            Path to generated video file
        """
        temp_dir = None
        
        try:
            # Create temporary directory
            temp_dir = tempfile.mkdtemp(prefix="video_gen_")
            logger.info(f"Using temporary directory: {temp_dir}")
            
            # Split into scenes
            scenes = self.scene_processor.split_into_scenes(text)
            logger.info(f"Generated {len(scenes)} scenes")
            
            # Generate slides and audio
            slides = []
            audios = []
            
            for idx, scene in enumerate(scenes):
                # Generate slide
                slide_path = self.slide_generator.generate_slide(scene, idx, temp_dir)
                slides.append(slide_path)
                
                # Generate audio
                audio_path, duration = self.audio_generator.generate_narration(scene, idx, temp_dir)
                if audio_path:
                    audios.append((audio_path, duration))
            
            # Verify we have matching slides and audio
            if len(slides) != len(audios):
                logger.warning(f"Mismatch: {len(slides)} slides vs {len(audios)} audio files")
            
            # Compose video
            self.video_composer.compose_video(slides, audios, output_file)
            
            logger.info(f"Video generation complete: {output_file}")
            return output_file
        
        except Exception as e:
            logger.error(f"Video generation failed: {e}")
            raise
        
        finally:
            # Cleanup temp directory
            if temp_dir and Path(temp_dir).exists():
                try:
                    shutil.rmtree(temp_dir)
                    logger.info(f"Cleaned up temporary directory: {temp_dir}")
                except Exception as e:
                    logger.warning(f"Failed to cleanup temp directory: {e}")


# Example usage
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Automated Video Generator")
    parser.add_argument("input_file", help="Path to input text file")
    parser.add_argument("-o", "--output", default="output_video.mp4", help="Output video file path")
    parser.add_argument("-c", "--config", default="config.json", help="Configuration file path")
    parser.add_argument("--duration", type=float, help="Slide duration in seconds")
    parser.add_argument("--resolution", help="Resolution (e.g., 1280x720)")
    parser.add_argument("--font-size", type=int, help="Font size")
    
    args = parser.parse_args()
    
    try:
        # Load configuration
        config = VideoGeneratorConfig(args.config)
        
        # Override with command line args
        if args.duration:
            config.set("slide_duration", args.duration)
        if args.resolution:
            w, h = map(int, args.resolution.split('x'))
            config.set("resolution", (w, h))
        if args.font_size:
            config.set("font_size", args.font_size)
        
        logger.info(f"Configuration:\n{config}")
        
        # Generate video
        generator = VideoGenerator(config)
        output_path = generator.generate_from_file(args.input_file, args.output)
        
        print(f"\n✓ Video successfully generated: {output_path}")
        
    except Exception as e:
        logger.error(f"Failed to generate video: {e}")
        sys.exit(1)