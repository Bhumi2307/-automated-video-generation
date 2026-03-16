
#!/usr/bin/env python3
"""
Test script for video generator
"""

import os
from pathlib import Path
from video_generator import VideoGenerator, VideoGeneratorConfig

def test_basic_generation():
    """Test basic video generation"""
    print("=" * 70)
    print("TEST 1: Basic Video Generation")
    print("=" * 70)
    
    test_input = """Hello everyone!
    Welcome to Python.
    
    Python is powerful.
    Learn programming today.
    
    Start coding now!"""
    
    with open("test_input.txt", "w") as f:
        f.write(test_input)
    
    config = VideoGeneratorConfig()
    generator = VideoGenerator(config)
    
    try:
        output_path = generator.generate_from_file("test_input.txt", "test_video.mp4")
        print(f"✓ Video generated successfully: {output_path}")
        print(f"  File size: {Path(output_path).stat().st_size / 1024 / 1024:.2f} MB")
        return True
    except Exception as e:
        print(f"✗ Generation failed: {e}")
        return False


def test_custom_config():
    """Test with custom configuration"""
    print("\n" + "=" * 70)
    print("TEST 2: Custom Configuration")
    print("=" * 70)
    
    config = VideoGeneratorConfig()
    config.set("slide_duration", 3.0)
    config.set("resolution", (1920, 1080))
    config.set("font_size", 64)
    
    print(f"Configuration:\n{config}\n")
    
    test_input = "Welcome. Python Workshop. Learn Programming. Register Now."
    
    generator = VideoGenerator(config)
    
    try:
        output_path = generator.generate_from_text(test_input, "test_custom.mp4")
        print(f"✓ Custom video generated: {output_path}")
        return True
    except Exception as e:
        print(f"✗ Generation failed: {e}")
        return False


def test_error_handling():
    """Test error handling"""
    print("\n" + "=" * 70)
    print("TEST 3: Error Handling")
    print("=" * 70)
    
    config = VideoGeneratorConfig()
    generator = VideoGenerator(config)
    
    # Test empty input
    try:
        print("Testing empty input...")
        generator.generate_from_text("", "test_empty.mp4")
        print("✗ Should have raised error for empty input")
        return False
    except Exception as e:
        print(f"✓ Correctly caught error: {e}")
    
    # Test missing file
    try:
        print("Testing missing file...")
        generator.generate_from_file("nonexistent.txt", "test.mp4")
        print("✗ Should have raised error for missing file")
        return False
    except Exception as e:
        print(f"✓ Correctly caught error: {e}")
    
    return True


if __name__ == "__main__":
    results = []
    
    results.append(("Basic Generation", test_basic_generation()))
    results.append(("Custom Config", test_custom_config()))
    results.append(("Error Handling", test_error_handling()))
    
    print("\n" + "=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)
    
    for test_name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{test_name}: {status}")
    
    total_passed = sum(1 for _, r in results if r)
    print(f"\nTotal: {total_passed}/{len(results)} tests passed")