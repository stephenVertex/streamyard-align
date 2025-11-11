# StreamYard Video Aligner

Analyzes StreamYard webcam recordings and calculates precise frame offsets for alignment in video editors like Premiere Pro.

## Problem

StreamYard records each participant's webcam separately with time offsets in the filename like:
```
Kathy_S_Recording-David_Proctor-webcam-00h_00m_00s_330ms-StreamYard.mp4
```

These videos start at slightly different times, making them difficult to sync in video editors.

## Solution

This script analyzes the time offsets and provides frame-accurate alignment data:
1. Parses the time offset from each filename
2. Finds the earliest start time (reference frame)
3. Calculates frame offsets for each video
4. Shows exactly how many frames of padding needed at start/end

Use this information to align videos in Premiere Pro, DaVinci Resolve, or other editors where you can also apply color grading and other adjustments.

## Usage

### Analyze Videos (Default)

By default, the script analyzes videos and shows alignment data without creating files:

```bash
cd streamyard-align
uv run python align_videos.py ../*-StreamYard.mp4
```

Or with glob patterns:

```bash
uv run python align_videos.py /path/to/videos/*-StreamYard.mp4
```

This shows:
- **Alignment reference frame** - Which video starts earliest (e.g., frame 6)
- **Each video's start frame** and offset in milliseconds
- **Frame padding needed** at start and end for perfect alignment

### Example Output

```
Alignment reference:
  Min offset: 223ms (frame 6 @ 30 FPS)
  Max end time: 5800.22s
  Target duration: 5799.99s

ANALYSIS MODE - Use this information to align videos in your editor

[ANALYSIS] Processing David Proctor...
  Video starts at frame 9 (offset 330ms)
  Start padding: 0.107s (3 frames)
  End padding: 1811.931s (54357 frames)
```

Use these frame numbers to align videos in Premiere Pro, DaVinci Resolve, or Final Cut Pro.

### Create Aligned Videos (Optional)

If you want the script to create aligned videos with black padding:

```bash
uv run python align_videos.py --execute *-StreamYard.mp4
```

**Note:** This is slow for large 4K videos. Recommended to use a video editor instead.

### Generate Premiere Pro XML

You can generate an XML file that can be imported directly into Premiere Pro with all videos pre-aligned:

```bash
uv run python align_videos.py --xml-output aligned.xml *-StreamYard.mp4
```

This creates a Final Cut Pro XML file that Premiere Pro can import. Each video will be on its own track, starting at the correct frame for perfect alignment.

To import in Premiere Pro:
1. File → Import → Select the XML file
2. All videos will be imported as a sequence with proper alignment

### Options

- `--execute` - Actually create aligned video files (default is analysis only)
- `--fps N` - Frame rate for calculations (default: 30)
- `--output-dir DIR` - Output directory for created videos (default: aligned)
- `--xml-output FILE` - Generate Premiere Pro XML file with aligned tracks

## Output

Creates an `aligned/` directory with videos named like:
```
David_Proctor-webcam-aligned-StreamYard.mp4
Kathy-webcam-aligned-StreamYard.mp4
Leonardo-webcam-aligned-StreamYard.mp4
```

All videos will be the same length and perfectly synchronized.

## Requirements

- Python 3.13+
- ffmpeg and ffprobe (must be in PATH)
- uv (for running the script)

## How It Works

1. Parses offsets from filenames (e.g., `00h_00m_00s_330ms` → 330ms)
2. Finds minimum offset (earliest start)
3. For each video:
   - Adds black padding at start = (offset - min_offset)
   - Adds black padding at end to match longest video
4. Uses ffmpeg filter_complex to concatenate padding + original video
