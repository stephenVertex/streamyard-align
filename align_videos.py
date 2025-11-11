#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = []
# ///

import re
import subprocess
import json
from pathlib import Path
import sys
import argparse
import urllib.parse


def parse_offset(filename):
    """Extract time offset in milliseconds from StreamYard filename."""
    pattern = r'(\d+)h_(\d+)m_(\d+)s_(\d+)ms'
    match = re.search(pattern, filename)
    if match:
        hours, minutes, seconds, ms = map(int, match.groups())
        total_ms = hours * 3600000 + minutes * 60000 + seconds * 1000 + ms
        return total_ms
    return None


def extract_speaker_name(filename):
    """Extract speaker name from StreamYard filename."""
    # Pattern: Kathy_S_Recording-{NAME}-webcam-...
    match = re.search(r'-([^-]+)-webcam-', filename)
    if match:
        name = match.group(1).replace('_', ' ').strip()
        # Clean up trailing underscores
        name = name.rstrip('_').strip()
        return name
    return "Unknown"


def get_video_duration(video_path):
    """Get video duration in seconds using ffprobe."""
    cmd = [
        'ffprobe', '-v', 'error',
        '-show_entries', 'format=duration',
        '-of', 'json',
        str(video_path)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    data = json.loads(result.stdout)
    return float(data['format']['duration'])


def get_video_resolution(video_path):
    """Get video resolution using ffprobe."""
    cmd = [
        'ffprobe', '-v', 'error',
        '-select_streams', 'v:0',
        '-show_entries', 'stream=width,height',
        '-of', 'json',
        str(video_path)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    data = json.loads(result.stdout)
    stream = data['streams'][0]
    return stream['width'], stream['height']


def generate_premiere_xml(videos, min_offset, fps, output_file, width, height):
    """Generate a Final Cut Pro XML for Premiere Pro import."""
    # Sort videos by start frame for track assignment
    sorted_videos = sorted(videos, key=lambda v: v['offset_ms'])

    xml_lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<!DOCTYPE xmeml>',
        '<xmeml version="4">',
        '\t<sequence>',
        f'\t\t<name>StreamYard-Aligned</name>',
        '\t\t<rate>',
        f'\t\t\t<timebase>{fps}</timebase>',
        '\t\t\t<ntsc>FALSE</ntsc>',
        '\t\t</rate>',
        '\t\t<media>',
        '\t\t\t<video>',
        '\t\t\t\t<format>',
        '\t\t\t\t\t<samplecharacteristics>',
        '\t\t\t\t\t\t<width>{}</width>'.format(width),
        '\t\t\t\t\t\t<height>{}</height>'.format(height),
        '\t\t\t\t\t</samplecharacteristics>',
        '\t\t\t\t</format>',
    ]

    # Add each video as a track
    for idx, video in enumerate(sorted_videos, start=1):
        start_frame = int(((video['offset_ms'] - min_offset) / 1000.0) * fps)
        duration_frames = int(video['duration'] * fps)
        end_frame = start_frame + duration_frames

        # Convert path to file:// URL
        file_path = Path(video['path']).resolve()
        file_url = f"file://localhost{file_path}"

        xml_lines.extend([
            '\t\t\t\t<track>',
            f'\t\t\t\t\t<clipitem id="clipitem-{idx}">',
            f'\t\t\t\t\t\t<name>{video["speaker"]}</name>',
            '\t\t\t\t\t\t<enabled>TRUE</enabled>',
            f'\t\t\t\t\t\t<duration>{duration_frames}</duration>',
            '\t\t\t\t\t\t<rate>',
            f'\t\t\t\t\t\t\t<timebase>{fps}</timebase>',
            '\t\t\t\t\t\t\t<ntsc>FALSE</ntsc>',
            '\t\t\t\t\t\t</rate>',
            f'\t\t\t\t\t\t<start>{start_frame}</start>',
            f'\t\t\t\t\t\t<end>{end_frame}</end>',
            '\t\t\t\t\t\t<in>0</in>',
            f'\t\t\t\t\t\t<out>{duration_frames}</out>',
            f'\t\t\t\t\t\t<file id="file-{idx}">',
            f'\t\t\t\t\t\t\t<name>{file_path.name}</name>',
            f'\t\t\t\t\t\t\t<pathurl>{file_url}</pathurl>',
            '\t\t\t\t\t\t\t<rate>',
            f'\t\t\t\t\t\t\t\t<timebase>{fps}</timebase>',
            '\t\t\t\t\t\t\t\t<ntsc>FALSE</ntsc>',
            '\t\t\t\t\t\t\t</rate>',
            '\t\t\t\t\t\t\t<media>',
            '\t\t\t\t\t\t\t\t<video>',
            '\t\t\t\t\t\t\t\t\t<samplecharacteristics>',
            f'\t\t\t\t\t\t\t\t\t\t<width>{width}</width>',
            f'\t\t\t\t\t\t\t\t\t\t<height>{height}</height>',
            '\t\t\t\t\t\t\t\t\t</samplecharacteristics>',
            '\t\t\t\t\t\t\t\t</video>',
            '\t\t\t\t\t\t\t</media>',
            '\t\t\t\t\t\t</file>',
            '\t\t\t\t\t</clipitem>',
            '\t\t\t\t</track>',
        ])

    xml_lines.extend([
        '\t\t\t</video>',
        '\t\t</media>',
        '\t</sequence>',
        '</xmeml>',
    ])

    with open(output_file, 'w') as f:
        f.write('\n'.join(xml_lines))


def align_videos(video_files, output_dir='aligned', dry_run=False, fps=30, xml_output=None):
    """Align all StreamYard videos by adding padding."""
    output_path = Path(output_dir)

    if not dry_run:
        output_path.mkdir(exist_ok=True)

    if not video_files:
        print("No StreamYard video files found!")
        return

    # Parse offsets and durations
    videos = []
    for video_file in video_files:
        video_file = Path(video_file)
        offset = parse_offset(video_file.name)
        if offset is None:
            print(f"Warning: Could not parse offset for {video_file.name}")
            continue

        speaker = extract_speaker_name(video_file.name)
        duration = get_video_duration(video_file)
        width, height = get_video_resolution(video_file)

        videos.append({
            'path': video_file,
            'speaker': speaker,
            'offset_ms': offset,
            'duration': duration,
            'width': width,
            'height': height,
            'end_time': offset / 1000.0 + duration
        })

        print(f"{speaker}: offset={offset}ms, duration={duration:.2f}s")

    # Find alignment parameters
    min_offset = min(v['offset_ms'] for v in videos)
    max_end_time = max(v['end_time'] for v in videos)
    min_offset_frames = int((min_offset / 1000.0) * fps)

    print(f"\nAlignment reference:")
    print(f"  Min offset: {min_offset}ms (frame {min_offset_frames} @ {fps} FPS)")
    print(f"  Max end time: {max_end_time:.2f}s")
    print(f"  Target duration: {max_end_time - min_offset/1000.0:.2f}s\n")

    # Generate XML if requested
    if xml_output:
        # Use dimensions from first video (they should all be the same)
        xml_width = videos[0]['width']
        xml_height = videos[0]['height']
        generate_premiere_xml(videos, min_offset, fps, xml_output, xml_width, xml_height)
        print(f"✓ Generated XML: {xml_output}\n")

    if dry_run:
        print("ANALYSIS MODE - Use this information to align videos in your editor\n")
        print("To actually create video files, run with --execute\n")
    else:
        print("EXECUTION MODE - Creating aligned video files\n")
        print("Files to be created:")
        for video in videos:
            output_name = f"{video['speaker'].replace(' ', '_')}-webcam-aligned-StreamYard.mp4"
            output_file = output_path / output_name
            print(f"  {output_file}")
        print()

    # Process each video
    for video in videos:
        # Calculate padding needed
        start_padding = (video['offset_ms'] - min_offset) / 1000.0
        end_padding = max_end_time - video['end_time']

        # Calculate frame offsets
        start_frame_offset = int(start_padding * fps)
        end_frame_offset = int(end_padding * fps)
        video_start_frame = int((video['offset_ms'] / 1000.0) * fps)

        # Create output filename
        output_name = f"{video['speaker'].replace(' ', '_')}-webcam-aligned-StreamYard.mp4"
        output_file = output_path / output_name

        print(f"{'[ANALYSIS] ' if dry_run else ''}Processing {video['speaker']}...")
        print(f"  Video starts at frame {video_start_frame} (offset {video['offset_ms']}ms)")
        print(f"  Start padding: {start_padding:.3f}s ({start_frame_offset} frames)")
        print(f"  End padding: {end_padding:.3f}s ({end_frame_offset} frames)")

        if dry_run:
            print()
            continue

        # If no padding needed, just copy the file
        if start_padding < 0.001 and end_padding < 0.001:
            print(f"  No padding needed, copying file...")
            cmd = [
                'ffmpeg', '-y',
                '-i', str(video['path']),
                '-c', 'copy',
                str(output_file)
            ]
        else:
            # Build ffmpeg filter for padding
            filters = []

            # Add black padding at start if needed
            if start_padding > 0.001:
                filters.append(
                    f"color=c=black:s={video['width']}x{video['height']}:d={start_padding}:r=30[start];"
                )

            # Add black padding at end if needed
            if end_padding > 0.001:
                filters.append(
                    f"color=c=black:s={video['width']}x{video['height']}:d={end_padding}:r=30[end];"
                )

            # Concatenate
            if start_padding > 0.001 and end_padding > 0.001:
                concat_filter = "[start][0:v][end]concat=n=3:v=1:a=0[outv]"
            elif start_padding > 0.001:
                concat_filter = "[start][0:v]concat=n=2:v=1:a=0[outv]"
            else:  # end_padding > 0.001
                concat_filter = "[0:v][end]concat=n=2:v=1:a=0[outv]"

            filter_complex = ''.join(filters) + concat_filter

            # Build ffmpeg command
            cmd = [
                'ffmpeg', '-y',
                '-i', str(video['path']),
                '-filter_complex', filter_complex,
                '-map', '[outv]',
                '-c:v', 'libx264',
                '-preset', 'medium',
                '-crf', '23',
                str(output_file)
            ]

        # Run ffmpeg
        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode == 0:
            print(f"  ✓ Created {output_name}\n")
        else:
            print(f"  ✗ Error processing {video['speaker']}")
            print(f"  {result.stderr}\n")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description='Align StreamYard videos by parsing time offsets and adding padding',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Examples:
  %(prog)s *-StreamYard.mp4                         # Analyze alignment (default)
  %(prog)s --xml-output aligned.xml *-StreamYard.mp4  # Generate Premiere Pro XML
  %(prog)s --execute *-StreamYard.mp4               # Actually create aligned videos
  %(prog)s --fps 60 video1.mp4 video2.mp4           # Use 60 FPS for frame calculations
  uv run python %(prog)s *-StreamYard.mp4           # Run with uv
        '''
    )
    parser.add_argument('video_files', nargs='+', metavar='VIDEO_FILE',
                        help='StreamYard video files to align')
    parser.add_argument('--execute', action='store_true',
                        help='Actually create aligned video files (default is analysis only)')
    parser.add_argument('--fps', type=int, default=30,
                        help='Frame rate for calculations (default: 30)')
    parser.add_argument('--output-dir', default='aligned',
                        help='Output directory (default: aligned)')
    parser.add_argument('--xml-output', metavar='FILE',
                        help='Generate Premiere Pro XML file with aligned tracks')

    args = parser.parse_args()

    # Default is dry-run (analysis only), unless --execute is specified
    dry_run = not args.execute

    align_videos(args.video_files, output_dir=args.output_dir,
                 dry_run=dry_run, fps=args.fps, xml_output=args.xml_output)
