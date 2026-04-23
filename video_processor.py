import cv2
import torch
from PIL import Image
from transformers import CLIPProcessor, CLIPModel
from moviepy import VideoFileClip, concatenate_videoclips
import numpy as np
import os

class VideoProcessor:
    def __init__(self):
        print("Loading CLIP model...")
        self.model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32")
        self.processor = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
        print("Model loaded!")
        
    def analyze_video(self, video_path, prompt, interval=1.0, threshold=0.25):
        """Analyze video and find segments matching the prompt"""
        cap = cv2.VideoCapture(video_path)
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        frame_interval = int(fps * interval)
        
        scores = []
        timestamps = []
        frame_count = 0
        
        print(f"Video FPS: {fps}, Total frames: {total_frames}")
        
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break
                
            if frame_count % frame_interval == 0:
                # Convert BGR to RGB
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                image = Image.fromarray(frame_rgb)
                
                # Process with CLIP
                inputs = self.processor(
                    text=[prompt],
                    images=image,
                    return_tensors="pt",
                    padding=True
                )
                
                with torch.no_grad():
                    outputs = self.model(**inputs)
                    similarity = outputs.logits_per_image.item()
                    
                scores.append(similarity)
                timestamps.append(frame_count / fps)
                
                # Progress tracking
                progress = (frame_count / total_frames) * 100
                print(f"Progress: {progress:.1f}%", end='\r')
                
            frame_count += 1
        
        cap.release()
        print("\nAnalysis complete!")
        return timestamps, scores, fps
    
    def find_segments(self, timestamps, scores, threshold, min_duration=2.0, merge_gap=1.0):
        """Find continuous segments above threshold"""
        segments = []
        start = None
        
        for i, (time, score) in enumerate(zip(timestamps, scores)):
            if score >= threshold and start is None:
                start = time
            elif score < threshold and start is not None:
                end = time
                if end - start >= min_duration:
                    segments.append((start, end))
                start = None
        
        if start is not None:
            segments.append((start, timestamps[-1]))
        
        # Merge segments that are close together
        if segments and merge_gap > 0:
            merged = []
            current_start, current_end = segments[0]
            
            for start, end in segments[1:]:
                if start - current_end <= merge_gap:
                    current_end = end
                else:
                    merged.append((current_start, current_end))
                    current_start, current_end = start, end
            
            merged.append((current_start, current_end))
            segments = merged
        
        return segments
    
    def trim_video(self, input_path, output_path, segments):
        """Extract and concatenate video segments"""
        if not segments:
            return None
        
        print(f"Trimming video with {len(segments)} segments...")
        
        try:
            # Load video once
            video = VideoFileClip(input_path)
            print(f"Video duration: {video.duration}s")
            
            clips = []
            for i, (start, end) in enumerate(segments):
                print(f"Extracting segment {i+1}: {start:.2f}s - {end:.2f}s")
                
                # Ensure times are within video duration
                start = max(0, min(start, video.duration))
                end = max(0, min(end, video.duration))
                
                if start >= end:
                    print(f"Skipping invalid segment: start={start}, end={end}")
                    continue
                
                # Create subclip
                clip = video.subclipped(start, end)
                clips.append(clip)
            
            if not clips:
                print("No valid clips to concatenate")
                video.close()
                return None
            
            print("Concatenating clips...")
            # Concatenate all clips
            final_clip = concatenate_videoclips(clips, method="compose")
            
            print("Writing output video...")
            # Write output
            final_clip.write_videofile(
                output_path,
                codec='libx264',
                audio_codec='aac',
                temp_audiofile='temp-audio.m4a',
                remove_temp=True,
                logger=None,
                preset='medium',
                threads=4
            )
            
            # Clean up
            print("Cleaning up...")
            final_clip.close()
            for clip in clips:
                clip.close()
            video.close()
            
            print("Video trimming complete!")
            return output_path
            
        except Exception as e:
            print(f"Error in trim_video: {e}")
            import traceback
            traceback.print_exc()
            raise
    
    def process_video(self, video_path, prompt, output_path, 
                     interval=0.5, threshold=0.25, min_duration=2.0):
        """Complete pipeline to process video"""
        print(f"\n{'='*50}")
        print(f"Processing video: {video_path}")
        print(f"Prompt: '{prompt}'")
        print(f"Parameters: interval={interval}s, threshold={threshold}, min_duration={min_duration}s")
        print(f"{'='*50}\n")
        
        try:
            # Analyze
            timestamps, scores, fps = self.analyze_video(video_path, prompt, interval, threshold)
            
            # Find segments
            segments = self.find_segments(timestamps, scores, threshold, min_duration)
            
            print(f"\nFound {len(segments)} matching segments:")
            total_duration = 0
            for i, (start, end) in enumerate(segments):
                duration = end - start
                total_duration += duration
                print(f"  Segment {i+1}: {start:.2f}s - {end:.2f}s (duration: {duration:.2f}s)")
            
            if total_duration > 0:
                print(f"\nTotal extracted duration: {total_duration:.2f}s")
            
            if not segments:
                print("\n⚠️ No segments found matching the prompt.")
                print("Try:")
                print("  - Lowering the threshold")
                print("  - Using a different prompt")
                print("  - Checking if the video contains what you're looking for")
                return None, [], timestamps, scores
            
            # Trim video
            result = self.trim_video(video_path, output_path, segments)
            
            return result, segments, timestamps, scores
            
        except Exception as e:
            print(f"\n❌ Error during processing: {e}")
            import traceback
            traceback.print_exc()
            raise