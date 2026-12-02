#!/usr/bin/env python3
"""Seed a realistic demo script library for first-time Shorts Studio launches."""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from pathlib import Path


def _ts(hours_ago: float) -> str:
    return (datetime.now() - timedelta(hours=hours_ago)).isoformat(timespec="seconds")


def _wc(beats: dict[str, str]) -> tuple[int, int]:
    spoken = " ".join(v for v in beats.values() if v)
    n = len([w for w in re.findall(r"[A-Za-z0-9\$\x27\-]+", spoken) if re.search(r"[A-Za-z0-9]", w)])
    return n, round(n / 150 * 60)


def build_demo_library() -> dict:
    raw_items = [
        {
            "id": "s01-one-take-loop-hook",
            "number": 1,
            "series": "Creator Systems",
            "title": "The One-Take Infinite Loop Structure",
            "topic": "Short-form retention",
            "framework": "One-Take Loop",
            "style": "onyx",
            "status": "ready_to_post",
            "ocr_hook": "WHY 80% OF SHORTS DIE AT SECOND 29",
            "seo_phrase": "short-form video retention hook",
            "beats": {
                "hook": "Most creators lose half their viewers right before the loop because they signal the ending with words like 'so in summary.'",
                "value": "Instead, write your last seven words so they grammatically start your first sentence. *(Pause half a beat, lean slightly closer to the lens)* When the clip restarts, the viewer's brain doesn't notice the cut — they hear the hook a second time and watch-through jumps past 110%.",
                "cta": "If you build a **short-form video retention hook** this way, script the closing line *before* you write the middle beats.",
                "close": "Which is the exact reason why— *(loops straight back into 'Most creators lose half their viewers')*",
            },
            "publishing": {
                "yt_title": "Why 80% of Shorts Die at Second 29 (One-Take Loop Fix)",
                "yt_description": "A simple scripting trick to turn the last 7 words of any Short or Reel into an invisible infinite loop.\n\nTopics: short-form video retention hook, YouTube Shorts scripting, creator workflow.",
                "social_caption": "Stop saying 'so in summary' at the end of your Shorts. Write the last 7 words to lead straight back into line 1.",
                "linkedin_priority": True,
            },
            "notes": "Cut right on the breath after 'why' so the audio loop is seamless.",
            "created_at": _ts(30),
            "recorded_at": _ts(6.5),
            "updated_at": _ts(0.4),
            "raw_video": {
                "path": "recordings/take-01-one-take-loop.mov",
                "filename": "take-01-one-take-loop.mov",
                "size_mb": 114.2,
                "attached_at": _ts(6.4),
            },
            "edited_videos": [
                {
                    "path": "renders/s01-one-take-loop-onyx-v2.mp4",
                    "filename": "s01-one-take-loop-onyx-v2.mp4",
                    "style": "onyx",
                    "duration_s": 39,
                    "size_mb": 16.4,
                    "gate_status": "PASS · v2 Kinetic Type + -14 LUFS",
                    "linked_at": _ts(0.4),
                },
                {
                    "path": "renders/s01-one-take-loop-onyx-v1.mp4",
                    "filename": "s01-one-take-loop-onyx-v1.mp4",
                    "style": "onyx",
                    "duration_s": 41,
                    "size_mb": 15.8,
                    "gate_status": "PASS · v1 First Cut",
                    "linked_at": _ts(3.2),
                },
            ],
            "platforms": {"youtube": False, "instagram": False, "tiktok": False, "linkedin": False, "x": False, "site_embed": False},
        },
        {
            "id": "s02-ai-editing-pipeline",
            "number": 2,
            "series": "Launch Sprint",
            "title": "Automate Your Short-Form Edit Queue",
            "topic": "AI video workflow",
            "framework": "Problem -> Proof",
            "style": "linen",
            "status": "ready_to_post",
            "ocr_hook": "DROP 1 RAW FILE -> GET 3 EDITED CUTS",
            "seo_phrase": "local AI video editing pipeline",
            "beats": {
                "hook": "Recording takes ninety seconds, so why does getting a Short ready to post still eat three hours?",
                "value": "Separate talking from editing. Batch ten scripts in a teleprompter, drop the raw `.mov` files into one watched folder, and let your editing script trim dead air, burn captions, and write the finished `.mp4` right back to your library.",
                "cta": "With a **local AI video editing pipeline**, you review finished cuts instead of dragging timelines at midnight.",
                "close": "That's how solo founders ship daily without burning out—",
            },
            "publishing": {
                "yt_title": "How I Automated My Short-Form Video Queue Locally",
                "yt_description": "Batch record 10 scripts in 15 minutes and let a local script sync finished cuts back to your dashboard.",
                "social_caption": "Record in 90 seconds. Stop editing for 3 hours. Local JSON + watched folders beat bloated cloud tools.",
                "linkedin_priority": True,
            },
            "notes": "Show the Activity Log flipping from Recorded to Ready automatically.",
            "created_at": _ts(26),
            "recorded_at": _ts(5.0),
            "updated_at": _ts(1.2),
            "raw_video": {
                "path": "recordings/take-02-ai-queue.mov",
                "filename": "take-02-ai-queue.mov",
                "size_mb": 98.6,
                "attached_at": _ts(4.9),
            },
            "edited_videos": [
                {
                    "path": "renders/s02-ai-editing-pipeline-linen.mp4",
                    "filename": "s02-ai-editing-pipeline-linen.mp4",
                    "style": "linen",
                    "duration_s": 36,
                    "size_mb": 14.1,
                    "gate_status": "PASS · Linen Cut + Captions",
                    "linked_at": _ts(1.2),
                },
            ],
            "platforms": {"youtube": False, "instagram": False, "tiktok": False, "linkedin": False, "x": False, "site_embed": False},
        },
        {
            "id": "s03-eye-line-teleprompter",
            "number": 3,
            "series": "Creator Systems",
            "title": "Why Your Teleprompter Looks Obvious",
            "topic": "Camera presence",
            "framework": "Myth Bust",
            "style": "pearl",
            "status": "posted",
            "ocr_hook": "STOP READING WIDE TELEPROMPTER LINES",
            "seo_phrase": "natural eye contact teleprompter setup",
            "beats": {
                "hook": "People can tell you're reading a script in less than two seconds — not because of your voice, but because your eyes ping-pong left to right.",
                "value": "Narrow your teleprompter column, park the eye-line band right beneath your camera lens, and keep stage cues visually separated from spoken lines so you never accidentally read a direction out loud.",
                "cta": "Dial in a **natural eye contact teleprompter setup** once and every single one-take looks off the cuff.",
                "close": "And you'll never re-record five times because of stiff eyes again.",
            },
            "publishing": {
                "yt_title": "Fix Robotic Teleprompter Eyes in 30 Seconds",
                "yt_description": "Three layout tweaks that make reading a teleprompter look 100% natural on camera.",
                "social_caption": "Your viewers spot teleprompter eyes in 2 seconds. Narrow the column and lock the guide band under the lens.",
                "linkedin_priority": False,
            },
            "notes": "Live on YouTube Shorts, IG Reels, and TikTok.",
            "created_at": _ts(52),
            "recorded_at": _ts(44),
            "posted_at": _ts(18),
            "updated_at": _ts(18),
            "raw_video": {
                "path": "recordings/take-03-teleprompter-eyes.mov",
                "filename": "take-03-teleprompter-eyes.mov",
                "size_mb": 86.4,
                "attached_at": _ts(43.8),
            },
            "edited_videos": [
                {
                    "path": "renders/s03-eye-line-pearl.mp4",
                    "filename": "s03-eye-line-pearl.mp4",
                    "style": "pearl",
                    "duration_s": 34,
                    "size_mb": 12.9,
                    "gate_status": "PASS · Pearl Editorial",
                    "linked_at": _ts(28),
                },
            ],
            "platforms": {"youtube": True, "instagram": True, "tiktok": True, "linkedin": False, "x": True, "site_embed": False},
        },
        {
            "id": "s04-three-second-ocr-hook",
            "number": 4,
            "series": "Launch Sprint",
            "title": "The 0–3s On-Screen OCR Hook Rule",
            "topic": "Visual hooks",
            "framework": "Visual + Spoken",
            "style": "onyx",
            "status": "editing",
            "ocr_hook": "62% WATCH MUTED FOR THE FIRST 3 SECONDS",
            "seo_phrase": "silent autoplay video hook",
            "beats": {
                "hook": "If your first frame only shows your face and no context, mute scrollers swipe before they ever hear your opening line.",
                "value": "Pair your spoken hook with a bold five-word visual headline in the first three seconds. Keep it complementary — never just subtitles of what you're saying.",
                "cta": "Treat the **silent autoplay video hook** like a billboard on a highway: readable in one glance.",
                "close": "Because once they unmute at second three, you've already won the scroll.",
            },
            "publishing": {
                "yt_title": "The 3-Second Visual Hook Most Creators Ignore",
                "yt_description": "How to pair on-screen OCR hooks with spoken openers for higher 3-second hold rates.",
                "social_caption": "62% of people see your video muted first. Give them a 5-word reason to unmute.",
                "linkedin_priority": False,
            },
            "notes": "AI editor currently rendering v1 cut.",
            "created_at": _ts(22),
            "recorded_at": _ts(4.1),
            "updated_at": _ts(2.0),
            "raw_video": {
                "path": "recordings/take-04-ocr-hook.mov",
                "filename": "take-04-ocr-hook.mov",
                "size_mb": 103.5,
                "attached_at": _ts(4.0),
            },
            "edited_videos": [],
            "platforms": {"youtube": False, "instagram": False, "tiktok": False, "linkedin": False, "x": False, "site_embed": False},
        },
        {
            "id": "s05-batch-ten-scripts",
            "number": 5,
            "series": "Creator Systems",
            "title": "Record 10 Shorts in 20 Minutes Flat",
            "topic": "Batch production",
            "framework": "Step-by-Step",
            "style": "linen",
            "status": "recorded",
            "ocr_hook": "10 SHORTS. 1 LIGHTING SETUP. 20 MINUTES.",
            "seo_phrase": "batch recording short-form content",
            "beats": {
                "hook": "Setting up lights and a microphone once a day is the fastest way to quit posting by week three.",
                "value": "Queue ten tight scripts in your studio, open the teleprompter, hit record once, and advance with the arrow key between takes. *(Tap right arrow)* Attach each take right from the prompter footer and keep moving.",
                "cta": "When **batch recording short-form content** takes twenty minutes on Tuesday morning, your entire week is locked.",
                "close": "No scrambling for ideas on Friday afternoon.",
            },
            "publishing": {
                "yt_title": "How I Film 10 Shorts in 20 Minutes",
                "yt_description": "My exact single-session batch filming routine using a local teleprompter and take queue.",
                "social_caption": "Stop setting up your camera every day. Batch 10 tight scripts in one 20-minute sprint.",
                "linkedin_priority": True,
            },
            "notes": "Clean audio on take 2 — ready for AI edit.",
            "created_at": _ts(19),
            "recorded_at": _ts(2.8),
            "updated_at": _ts(2.8),
            "raw_video": {
                "path": "recordings/take-05-batch-ten.mov",
                "filename": "take-05-batch-ten.mov",
                "size_mb": 141.0,
                "attached_at": _ts(2.75),
            },
            "edited_videos": [],
            "platforms": {"youtube": False, "instagram": False, "tiktok": False, "linkedin": False, "x": False, "site_embed": False},
        },
        {
            "id": "s06-house-style-rotation",
            "number": 6,
            "series": "Product Teardowns",
            "title": "Why Every Clip Should Rotate 3 Visual Styles",
            "topic": "Visual identity",
            "framework": "Contrast + Payoff",
            "style": "onyx",
            "status": "ready_to_record",
            "ocr_hook": "ONYX vs LINEN vs PEARL",
            "seo_phrase": "consistent short-form visual branding",
            "beats": {
                "hook": "If every single Short on your profile uses the exact same template, returning viewers think they already watched your new upload.",
                "value": "Build three cohesive house styles — one dark high-contrast look, one warm editorial paper look, and one crisp studio light look. Rotate them across your calendar while keeping typography and pacing recognizable.",
                "cta": "That gives you **consistent short-form visual branding** without visual fatigue.",
                "close": "Same voice, fresh scroll-stop every single day.",
            },
            "publishing": {
                "yt_title": "The 3-Style Rotation That Keeps Your Feed Fresh",
                "yt_description": "Avoid visual fatigue across Shorts, Reels, and TikTok with a 3-theme house style system.",
                "social_caption": "1 template gets stale fast. 3 cohesive house styles keep your feed fresh and instantly recognizable.",
                "linkedin_priority": False,
            },
            "notes": "Film in front of the dark backdrop for Onyx contrast.",
            "created_at": _ts(14),
            "updated_at": _ts(14),
            "raw_video": None,
            "edited_videos": [],
            "platforms": {"youtube": False, "instagram": False, "tiktok": False, "linkedin": False, "x": False, "site_embed": False},
        },
        {
            "id": "s07-local-first-json-tools",
            "number": 7,
            "series": "Product Teardowns",
            "title": "Why Local JSON Beats Bloated Content Spreadsheets",
            "topic": "Developer tools",
            "framework": "Hot Take",
            "style": "pearl",
            "status": "ready_to_record",
            "ocr_hook": "YOUR AI AGENT CAN'T READ YOUR NOTION BOARD FAST",
            "seo_phrase": "local-first creator studio",
            "beats": {
                "hook": "Cloud content calendars were built for humans clicking around — not for local video scripts and AI agents rendering files on your Mac.",
                "value": "When your script library is a plain JSON file on disk, any script, FFmpeg pipeline, or AI coding agent can read the spoken beats, attach the finished `.mp4`, and flip the status to Ready in ten milliseconds.",
                "cta": "A **local-first creator studio** turns your laptop into a real production machine.",
                "close": "Zero subscriptions, zero cloud uploads just to preview your own footage.",
            },
            "publishing": {
                "yt_title": "Why I Replaced Notion With a Local JSON Video Studio",
                "yt_description": "Local-first JSON + instant video streaming + automatic AI activity logs with zero dependencies.",
                "social_caption": "Cloud tools choke on 500MB raw .mov files. Local JSON + instant range streaming wins every time.",
                "linkedin_priority": True,
            },
            "notes": "Great angle for dev & founder audience on X and LinkedIn.",
            "created_at": _ts(9),
            "updated_at": _ts(9),
            "raw_video": None,
            "edited_videos": [],
            "platforms": {"youtube": False, "instagram": False, "tiktok": False, "linkedin": False, "x": False, "site_embed": False},
        },
        {
            "id": "s08-loudness-lufs-mistake",
            "number": 8,
            "series": "Launch Sprint",
            "title": "The -14 LUFS Audio Fix Everyone Skips",
            "topic": "Audio polish",
            "framework": "Quick Win",
            "style": "linen",
            "status": "ready_to_record",
            "ocr_hook": "WHY YOUR SHORTS SOUND QUIETER THAN EVERYONE ELSE",
            "seo_phrase": "YouTube Shorts audio loudness -14 LUFS",
            "beats": {
                "hook": "Viewers forgive average camera quality in a heartbeat, but they swipe away from quiet, muddy audio in under two seconds.",
                "value": "Before you export, normalize integrated loudness to minus fourteen LUFS with a true-peak ceiling at minus one dB, and cut low-end room rumble below eighty hertz.",
                "cta": "Locking in **YouTube Shorts audio loudness -14 LUFS** makes a laptop mic sound studio-grade.",
                "close": "Put it in your export script once and never fiddle with volume sliders again.",
            },
            "publishing": {
                "yt_title": "Why Your Shorts Sound Quiet (The -14 LUFS Fix)",
                "yt_description": "The exact loudness target for YouTube Shorts, Instagram Reels, and TikTok.",
                "social_caption": "Bad video gets watched. Quiet, muddy audio gets swiped in 2 seconds. Normalize to -14 LUFS.",
                "linkedin_priority": False,
            },
            "notes": "",
            "created_at": _ts(6),
            "updated_at": _ts(6),
            "raw_video": None,
            "edited_videos": [],
            "platforms": {"youtube": False, "instagram": False, "tiktok": False, "linkedin": False, "x": False, "site_embed": False},
        },
        {
            "id": "s09-ab-test-hooks",
            "number": 9,
            "series": "Launch Sprint",
            "title": "How to A/B Test Two Hooks on the Same Body",
            "topic": "Hook testing",
            "framework": "Experiment",
            "style": "onyx",
            "status": "posted",
            "ocr_hook": "1 BODY. 2 HOOKS. 3X REACH.",
            "seo_phrase": "A/B testing short-form hooks",
            "beats": {
                "hook": "You don't need twice as many video ideas — you need two different first sentences for your best ideas.",
                "value": "Record the first five seconds twice: once as a contrarian callout, once as a direct 'how-to' result. Keep the exact same middle explanation and track which opener holds more viewers past second five.",
                "cta": "Systematic **A/B testing short-form hooks** turns lucky hits into a repeatable playbook.",
                "close": "Same shoot, double the signal.",
            },
            "publishing": {
                "yt_title": "Double Your Shorts Views Without Writing New Scripts",
                "yt_description": "Record two 5-second hooks for the same core body to systematically improve 3-second retention.",
                "social_caption": "Film 2 hooks for the same 30-second body. Best way to learn what actually stops the scroll.",
                "linkedin_priority": True,
            },
            "notes": "Variant B outperformed Variant A by 2.4x in first 48h.",
            "created_at": _ts(64),
            "recorded_at": _ts(56),
            "posted_at": _ts(36),
            "updated_at": _ts(36),
            "raw_video": {
                "path": "recordings/take-09-ab-hooks.mov",
                "filename": "take-09-ab-hooks.mov",
                "size_mb": 92.3,
                "attached_at": _ts(55.8),
            },
            "edited_videos": [
                {
                    "path": "renders/s09-ab-test-hooks-onyx.mp4",
                    "filename": "s09-ab-test-hooks-onyx.mp4",
                    "style": "onyx",
                    "duration_s": 33,
                    "size_mb": 13.4,
                    "gate_status": "PASS · Onyx Cut",
                    "linked_at": _ts(46),
                },
            ],
            "platforms": {"youtube": True, "instagram": True, "tiktok": False, "linkedin": True, "x": False, "site_embed": False},
        },
        {
            "id": "s10-zero-pause-jump-cuts",
            "number": 10,
            "series": "Product Teardowns",
            "title": "Tightening Speech Cuts Without Clipping Words",
            "topic": "Editing craft",
            "framework": "Deep Dive",
            "style": "pearl",
            "status": "draft",
            "ocr_hook": "STOP CHOPPING OFF YOUR WORD ENDINGS",
            "seo_phrase": "clean jump cut pacing for Shorts",
            "beats": {
                "hook": "Auto-silence removers make your videos feel frantic because they slice right through the trailing 's' and 't' sounds at the end of sentences.",
                "value": "Keep a forty-millisecond tail after every spoken word and only cut whole breaths or dead pauses between complete thoughts.",
                "cta": "That gives you **clean jump cut pacing for Shorts** that feels sharp instead of robotic.",
                "close": "Fast enough to hold attention, human enough to trust.",
            },
            "publishing": {
                "yt_title": "",
                "yt_description": "",
                "social_caption": "",
                "linkedin_priority": False,
            },
            "notes": "Draft idea — add waveform visual comparison before moving to To Record.",
            "created_at": _ts(3.5),
            "updated_at": _ts(3.5),
            "raw_video": None,
            "edited_videos": [],
            "platforms": {"youtube": False, "instagram": False, "tiktok": False, "linkedin": False, "x": False, "site_embed": False},
        },
    ]

    scripts = []
    for item in raw_items:
        wc, est = _wc(item["beats"])
        item["word_count"] = wc
        item["est_seconds"] = est
        item["qa_sheet"] = None
        item["plan_notes"] = item.get("plan_notes", "")
        item["last_updated_at"] = item["updated_at"]
        scripts.append(item)

    return {
        "version": 1,
        "updated_at": datetime.now().isoformat(timespec="seconds"),
        "scripts": scripts,
    }


def seed_demo_library(db_path: Path):
    db_path.parent.mkdir(parents=True, exist_ok=True)
    lib = build_demo_library()
    db_path.write_text(json.dumps(lib, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return lib


if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "data" / "library.json"
    seed_demo_library(out)
    print(f"Seeded {out}")
