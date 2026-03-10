"""
SM-2 Spaced Repetition Algorithm
Pure Python implementation of the SuperMemo SM-2 algorithm.

The SM-2 algorithm calculates optimal review intervals based on:
- quality: User's self-assessment of recall quality (0-5)
- repetitions: Number of times successfully recalled
- easiness: Item difficulty factor (>= 1.3)
- interval: Current interval in days

Reference: https://en.wikipedia.org/wiki/SuperMemo#SM-2
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta


@dataclass
class SM2Card:
    """Represents the spaced repetition state of a single quiz question."""
    repetitions: int = 0
    easiness: float = 2.5
    interval: int = 0  # days

    def to_dict(self) -> dict:
        return {
            "repetitions": self.repetitions,
            "easiness": round(self.easiness, 2),
            "interval": self.interval,
        }


class SM2:
    """
    SM-2 Spaced Repetition Algorithm.

    Quality scale:
        0 - Complete blackout, no recall at all
        1 - Incorrect response, but upon seeing correct answer, remembered
        2 - Incorrect response, but correct answer seemed easy to recall
        3 - Correct response with serious difficulty
        4 - Correct response after hesitation
        5 - Perfect response, instant recall
    """

    MIN_EASINESS = 1.3

    @staticmethod
    def review(card: SM2Card, quality: int) -> SM2Card:
        """
        Process a review and return updated card state.

        Args:
            card: Current SM2Card state
            quality: Quality of recall (0-5)

        Returns:
            New SM2Card with updated state
        """
        quality = max(0, min(5, quality))  # Clamp to 0-5

        # Update easiness factor
        new_easiness = card.easiness + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
        new_easiness = max(SM2.MIN_EASINESS, new_easiness)

        if quality < 3:
            # Failed recall — reset
            return SM2Card(
                repetitions=0,
                easiness=new_easiness,
                interval=1,
            )

        # Successful recall
        if card.repetitions == 0:
            new_interval = 1
        elif card.repetitions == 1:
            new_interval = 6
        else:
            new_interval = round(card.interval * new_easiness)

        return SM2Card(
            repetitions=card.repetitions + 1,
            easiness=new_easiness,
            interval=new_interval,
        )

    @staticmethod
    def next_review_date(card: SM2Card, from_date: datetime = None) -> datetime:
        """
        Calculate the next review date.

        Args:
            card: SM2Card with current state
            from_date: Base date (default: now)

        Returns:
            datetime of next scheduled review
        """
        if from_date is None:
            from_date = datetime.utcnow()
        return from_date + timedelta(days=card.interval)

    @staticmethod
    def is_due(card: SM2Card, next_review: datetime) -> bool:
        """Check if a card is due for review."""
        return datetime.utcnow() >= next_review


# Convenience functions for direct use
def calculate_next_review(quality: int, repetitions: int = 0, easiness: float = 2.5, interval: int = 0) -> dict:
    """
    Calculate the next review state from raw values.

    Args:
        quality: Quality of recall (0-5)
        repetitions: Current repetition count
        easiness: Current easiness factor
        interval: Current interval in days

    Returns:
        Dict with updated repetitions, easiness, interval, next_review_date
    """
    card = SM2Card(repetitions=repetitions, easiness=easiness, interval=interval)
    updated = SM2.review(card, quality)
    next_date = SM2.next_review_date(updated)

    return {
        **updated.to_dict(),
        "next_review_date": next_date.isoformat(),
    }
