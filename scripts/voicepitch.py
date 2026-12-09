"""Find sustained, unusually high and loud passages in assembled narration."""
from bisect import bisect_right
import numpy as np

from common import db, load_audio, read, write

RATE = 8000
HOP = 80
FRAME = 400
WINDOW = 50  # 0.5 s at one estimate per 10 ms
PITCH_RATIO = 1.6
LEVEL_RISE = 3.0
CACHE_VERSION = 1


def measure(audio):
    """Return center times, fundamental frequencies (NaN for unvoiced frames), and RMS in dBFS."""
    frames = np.lib.stride_tricks.sliding_window_view(audio, FRAME)[::HOP] if len(audio) >= FRAME else []
    times = (np.arange(len(frames)) * HOP + FRAME / 2) / RATE
    pitch = np.full(len(frames), np.nan)
    level = np.empty(len(frames))
    # Check 65–440 Hz. Prefer the first near-best peak over its multiples.
    lags = np.arange(17, 125)
    for start in range(0, len(frames), 1024):
        x = frames[start:start + 1024].copy()
        x -= x.mean(axis=1, keepdims=True)
        level[start:start + len(x)] = db(np.sqrt(np.mean(x ** 2, axis=1)))
        spectrum = np.fft.rfft(x, n=1024)
        correlation = np.fft.irfft(abs(spectrum) ** 2)[:, lags]
        energy = np.pad(np.cumsum(x ** 2, axis=1, dtype=np.float64), ((0, 0), (1, 0)))
        overlap = np.sqrt(energy[:, FRAME - lags] * (energy[:, -1:] - energy[:, lags]))
        correlation /= np.maximum(overlap, 1e-10)
        center = correlation[:, 1:-1]
        peaks = (center > correlation[:, :-2]) & (center >= correlation[:, 2:])
        best = np.max(np.where(peaks, center, 0), axis=1)
        eligible = peaks & (center >= np.maximum(0.78, 0.92 * best[:, None]))
        voiced = np.flatnonzero(eligible.any(axis=1) & (level[start:start + len(x)] > -42))
        k = eligible[voiced].argmax(axis=1) + 1
        left, mid, right = (correlation[voiced, k + i] for i in (-1, 0, 1))
        offset = 0.5 * (left - right) / (left - 2 * mid + right)
        pitch[start + voiced] = RATE / (lags[k] + offset)
    return times, pitch, level


def scan(times, pitch, level, sentences):
    """Report events once per burst. Compare the voiced burst to surrounding voiced audio."""
    voiced = np.isfinite(pitch)
    if not voiced.any():
        return {'median_hz': None, 'events': []}
    median = float(np.median(pitch[voiced]))
    normal = voiced & (pitch <= PITCH_RATIO * median)
    typical = np.median(level[normal])
    high = voiced & ~normal
    # A single frame or a short tonal transition cannot trigger the check.
    starts = np.flatnonzero(high & ~np.r_[False, high[:-1]])
    ends = np.flatnonzero(high & ~np.r_[high[1:], False]) + 1
    sustained = np.zeros(len(high), dtype=bool)
    for a, b in zip(starts, ends):
        if b - a >= 12:
            sustained[a:b] = True
    events = []
    ordered = sorted((s['start'], s['end'], sid) for sid, s in sentences.items())
    sentence_starts = [s[0] for s in ordered]
    for a in range(0, max(0, len(high) - WINDOW + 1), 5):
        b = a + WINDOW
        if np.count_nonzero(sustained[a:b]) < 12:
            continue
        flagged = high[a:b]
        around = slice(max(0, a - 300), min(len(high), b + 300))
        neighbors = level[around][normal[around]]
        reference = np.median(neighbors) if len(neighbors) >= 30 else typical
        rise = 10 * np.log10(np.mean(10 ** (level[a:b][flagged] / 10))) - reference
        if rise <= LEVEL_RISE:
            continue
        indices = a + np.flatnonzero(flagged)
        start, end = float(times[indices[0]]), float(times[indices[-1]] + HOP / RATE)
        hz = float(np.median(pitch[indices]))
        at = bisect_right(sentence_starts, start) - 1
        sid = ordered[at][2] if at >= 0 and start <= ordered[at][1] else None
        if events and events[-1]['sentence'] == sid and start <= events[-1]['end'] + 0.12:
            previous = events[-1]
            previous['end'] = round(max(end, previous['end']), 3)
            if rise > previous['rise_db']:
                previous.update(hz=round(hz, 1), rise_db=round(float(rise), 2))
        else:
            events.append({'sentence': sid, 'start': round(start, 3), 'end': round(end, 3),
                           'hz': round(hz, 1), 'rise_db': round(float(rise), 2)})
    return {'median_hz': round(median, 1), 'events': events}


def report(d):
    """Check generated Vbee narration. Reuse results only for the same audio and timing files."""
    audio, timing = d / 'voice' / 'voice.wav', d / 'voice' / 'timing.json'
    brief = d / 'brief.json'
    if not all(p.is_file() for p in (audio, timing, brief)):
        return None
    config, clock = read(brief), read(timing)
    if (config.get('voice') or {}).get('provider') != 'vbee' or config.get('mode') == 'narration' or clock.get('mock'):
        return None
    cache = d / 'voice' / 'pitchcheck.json'
    key = [CACHE_VERSION, audio.stat().st_size, audio.stat().st_mtime_ns, timing.stat().st_mtime_ns]
    saved = read(cache) if cache.is_file() else {}
    if saved.get('key') == key:
        return saved['report']
    result = scan(*measure(load_audio(audio, RATE)), clock['sentences'])
    write(cache, {'key': key, 'report': result})
    return result


def describe(event):
    return (f'{event["sentence"] or "?"} at {event["start"]:.2f}s '
            f'({event["hz"]:.0f} Hz, +{event["rise_db"]:.1f} dB)')
