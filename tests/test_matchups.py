import math
import pathlib
import shutil

import pytest
import rich

import frc_schedule_analyzer as fsched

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


@pytest.fixture(scope="session")
def generator24() -> fsched.CandidateGenerator:
    """A matchup generator with 24 teams."""
    generator = fsched.CandidateGenerator()
    generator.generate_matchups(24)
    return generator


class TestMatchup:
    """Test matchup functionality."""

    def test_matchup_properties(self) -> None:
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


class TestGenerator:
    """Generate matchup candidates."""

    def test_generate_candidates(self) -> None:
        """Generate matchup candidates."""
        # Arrange
        generator = fsched.CandidateGenerator()
        num_teams = 12
        # Act
        generator.generate_matchups(num_teams)
        # Assert
        assert generator.num_sides == generator.calculate_quantity_sides(num_teams)
        assert len(generator) == generator.calculate_quantity_candidates(num_teams)

    def test_copy_candidates(self) -> None:
        """Copy the list of matchups."""
        # Arrange
        generator = fsched.CandidateGenerator()
        num_teams = 12
        generator.generate_matchups(num_teams)
        # Act
        candidates = generator.copy_all_matchups()
        # Assert
        assert id(candidates) != id(generator._candidates)  # We made a copy.
        assert isinstance(candidates, list)
        assert len(candidates) == len(generator)
        for copied_matchup, matchup in zip(candidates, generator._candidates):
            assert isinstance(matchup, fsched.Matchup)
            assert id(copied_matchup) == id(matchup)  # We did NOT make a deep copy!
    

        



class TestSchedule:
    """Test the Schedule class."""

    def test_sched(self, generator24) -> None:
        # Arrange
        sched = fsched.Schedule(generator24)
        sched.shuffle_candidates()
        # Act
        sched.add_match()
        rich.print(sched[0])
        





def test_generator() -> None:
    """Calculate all possible matchups."""
    # Arrange
    mgen = fsched.CandidateGenerator()
    num_teams = 18
    # Act
    mgen.generate_matchups(num_teams)
    # Assert
    assert mgen.num_teams == num_teams
    assert mgen.num_sides == mgen.calculate_quantity_sides(num_teams)
    assert len(mgen) < mgen.calculate_quantity_matchups(num_teams)

