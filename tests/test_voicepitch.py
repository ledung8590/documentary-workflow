"""Offline regression tests for sudden pitch and level changes in Vbee voices."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import gate
import voicepitch
from common import save_wav, write


def tone(hz, amplitude, duration):
    t = np.arange(round(duration * voicepitch.RATE)) / voicepitch.RATE
    return amplitude * np.sin(2 * np.pi * hz * t)


def narration(hz=264, amplitude=0.17, duration=0.35):
    return np.concatenate([tone(130, 0.1, 2), tone(hz, amplitude, duration), tone(130, 0.1, 2)])


def test_high_loud_burst_is_reported_once_and_assigned_to_sentence():
    clock = {'S041': {'start': 1.6, 'end': 2.8}}
    report = voicepitch.scan(*voicepitch.measure(narration()), clock)
    assert report['median_hz'] == pytest.approx(130, abs=1)
    event, = report['events']
    assert event['sentence'] == 'S041'
    assert event['start'] == pytest.approx(2, abs=0.06)
    assert event['end'] == pytest.approx(2.35, abs=0.06)
    assert event['hz'] == pytest.approx(264, abs=2)
    assert event['rise_db'] == pytest.approx(4.6, abs=0.5)


@pytest.mark.parametrize('audio', [
    narration(amplitude=0.1),  # high only
    narration(hz=130),  # loud only
    narration(duration=0.08),  # short transition
    np.zeros(voicepitch.RATE),
    np.zeros(20),
])
def test_pitch_gate_ignores_isolated_or_unvoiced_changes(audio):
    assert voicepitch.scan(*voicepitch.measure(audio), {})['events'] == []


def test_dominant_harmonic_does_not_double_fundamental():
    audio = tone(130, 0.06, 1) + tone(260, 0.15, 1)
    _, pitch, _ = voicepitch.measure(audio)
    assert np.nanmedian(pitch) == pytest.approx(130, abs=1)


def test_gate_rechecks_rebuilt_voice(tmp_path, monkeypatch):
    write(tmp_path / 'state.json', {})
    write(tmp_path / 'timeline.json', {'duration': 5, 'tracks': []})
    write(tmp_path / 'brief.json', {'mode': 'tts', 'voice': {'provider': 'vbee'}})
    timing = tmp_path / 'voice' / 'timing.json'
    write(timing, {'sentences': {'S041': {'start': 1.6, 'end': 2.8}}})
    audio = tmp_path / 'voice' / 'voice.wav'
    save_wav(audio, narration(), voicepitch.RATE)
    monkeypatch.setattr(gate, 'deliver_checks', lambda *args: [])

    ok, findings = gate.gate(str(tmp_path), 'deliver', quiet=True)
    assert not ok
    _, key, message = findings[0]
    assert key == 'voice-pitch'
    assert 'S041' in message

    write(timing, {'mock': True})
    assert voicepitch.report(tmp_path) is None
    write(timing, {'sentences': {'S041': {'start': 1.6, 'end': 2.8}}})
    save_wav(audio, narration(amplitude=0.1), voicepitch.RATE)
    assert gate.gate(str(tmp_path), 'deliver', quiet=True) == (True, [])
