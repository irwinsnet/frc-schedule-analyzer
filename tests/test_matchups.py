import datetime
import pathlib
import shutil

import pytest

import fsched

OUTPUT_PATH = pathlib.Path(__file__).parent / "output"
DATA_PATH = pathlib.Path(__file__).parent / "data"


@pytest.fixture
def output_path() -> pathlib.Path:
    """Path to an empty output folder."""
    if not OUTPUT_PATH.exists():
        OUTPUT_PATH.mkdir()
    for item in OUTPUT_PATH.iterdir():
        if item.is_dir():
            shutil.rmtree(item)
        else:
            item.unlink()
    return OUTPUT_PATH


class TestMatchup:
    """Test matchup functionality."""

    def test_machup_properties(self) -> None:
        """Test team, duels, and partners."""
        # Act
        matchup = fsched.Matchup((1, 2, 3), (4, 5, 6))
        # Assert
        assert matchup.teams == frozenset([1, 2, 3, 4, 5, 6])
        assert matchup.matchup == frozenset([frozenset([1, 2, 3]), frozenset([4, 5, 6])])
        assert matchup.partners == frozenset([
            frozenset([1, 2]), frozenset([1, 3]), frozenset([2, 3]),
            frozenset([4, 5]), frozenset([5, 6]), frozenset([4, 6])
        ])
        expected_duels = frozenset({
            frozenset({1, 4}), frozenset([1, 5]), frozenset([1, 6]),
            frozenset([2, 4]), frozenset([2, 5]), frozenset([2, 6]),
            frozenset([3, 4]), frozenset([3, 5]), frozenset([3, 6])
        })
        assert matchup.duels == expected_duels


def test_generator() -> None:
    """Calculate all possible matchups."""
    # Arrange
    mgen = fsched.MatchupGenerator()
    num_teams = 18
    # Act
    mgen.generate_matchups(num_teams)
    # Assert
    assert mgen.num_teams == num_teams
    assert mgen.num_sides == mgen.calculate_quantity_sides(num_teams)
    assert len(mgen) < mgen.calculate_quantity_matchups(num_teams)

