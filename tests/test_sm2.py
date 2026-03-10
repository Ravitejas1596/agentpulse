"""
Tests for the SM-2 spaced repetition algorithm.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from db.sm2 import SM2, SM2Card, calculate_next_review
from datetime import datetime


def test_first_review_correct():
    card = SM2Card()
    updated = SM2.review(card, quality=5)
    assert updated.repetitions == 1
    assert updated.interval == 1


def test_second_review_correct():
    card = SM2Card(repetitions=1, easiness=2.5, interval=1)
    updated = SM2.review(card, quality=5)
    assert updated.repetitions == 2
    assert updated.interval == 6


def test_third_review_correct():
    card = SM2Card(repetitions=2, easiness=2.5, interval=6)
    updated = SM2.review(card, quality=5)
    assert updated.repetitions == 3
    assert updated.interval == round(6 * updated.easiness)


def test_failed_review_resets():
    card = SM2Card(repetitions=5, easiness=2.5, interval=30)
    updated = SM2.review(card, quality=2)
    assert updated.repetitions == 0
    assert updated.interval == 1


def test_easiness_decreases_with_low_quality():
    card = SM2Card(easiness=2.5)
    updated = SM2.review(card, quality=3)
    assert updated.easiness < 2.5


def test_easiness_increases_with_high_quality():
    card = SM2Card(easiness=2.5)
    updated = SM2.review(card, quality=5)
    assert updated.easiness > 2.5


def test_easiness_never_below_minimum():
    card = SM2Card(easiness=SM2.MIN_EASINESS)
    updated = SM2.review(card, quality=0)
    assert updated.easiness >= SM2.MIN_EASINESS


def test_next_review_date():
    card = SM2Card(repetitions=1, easiness=2.5, interval=5)
    from datetime import timedelta
    now = datetime.utcnow()
    next_date = SM2.next_review_date(card, from_date=now)
    assert next_date == now + timedelta(days=5)


def test_calculate_next_review_helper():
    result = calculate_next_review(quality=5, repetitions=0, easiness=2.5, interval=0)
    assert "repetitions" in result
    assert "easiness" in result
    assert "interval" in result
    assert "next_review_date" in result
