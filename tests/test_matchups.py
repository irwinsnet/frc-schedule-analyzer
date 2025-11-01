import math
import pathlib
import shutil

import pytest
import rich
import sys

import frc_schedule_explorer as fsched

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


@pytest.fixture(scope="session")
def generator18() -> fsched.CandidateGenerator:
    """A matchup generator with 18 teams."""
    generator = fsched.CandidateGenerator()
    generator.generate_matchups(18)
    return generator


@pytest.fixture
def verbose_output(output_path):
    """Produce verbose output."""
    return fsched.OutputManager(verbose=True, output_path=output_path)


@pytest.fixture
def standard_output(output_path):
    """Produce verbose output."""
    return fsched.OutputManager(verbose=False, output_path=output_path)



class TestMatchup:
    """Test matchup functionality."""

    def test_matchup_properties(self) -> None:
        """Test team, duels, and partners."""
        # Act
        matchup = fsched.Matchup((1, 2, 3), (4, 5, 6))
        # Assert
        assert matchup.teams == frozenset([1, 2, 3, 4, 5, 6])
        assert matchup.matchup == frozenset([frozenset([1, 2, 3]), frozenset([4, 5, 6])])
        assert matchup.partnerships == frozenset([
            frozenset([1, 2]), frozenset([1, 3]), frozenset([2, 3]),
            frozenset([4, 5]), frozenset([5, 6]), frozenset([4, 6])
        ])
        expected_duels = frozenset({
            frozenset({1, 4}), frozenset([1, 5]), frozenset([1, 6]),
            frozenset([2, 4]), frozenset([2, 5]), frozenset([2, 6]),
            frozenset([3, 4]), frozenset([3, 5]), frozenset([3, 6])
        })
        assert matchup.duels == expected_duels

    def test_object_sizes(self)->None:
        """Calculate the amount of memory taken up by a Matchup object."""
        int_size = sys.getsizeof(75)
        print("Integer 75:", int_size)
        matchup_base_size = fsched.Matchup((1, 2, 3), (4, 5, 6))
        print("Matchup:", sys.getsizeof(matchup_base_size))
        fz_size = sys.getsizeof(frozenset())
        side_size = sys.getsizeof(frozenset([34, 35, 36]))
        print("Frozen Set Size:", fz_size)
        print("Side Size:", side_size)



class TestGenerator:
    """Generate matchup candidates."""

    def test_generate_candidates(self, verbose_output: fsched.OutputManager) -> None:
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

    def test_add_match(self, generator18, output_path) -> None:
        """Add a match to the schedule."""
        # Arrange
        output_mgr = fsched.OutputManager(output_path=output_path)
        sched = fsched.Schedule(generator18, output=output_mgr)
        sched.shuffle_candidates()
        # Act
        sched.add_match()
        # Assert
        assert len(sched) == 1
        matchup = sched[0]
        assert isinstance(matchup, fsched.Matchup)
        assert len(matchup.teams) == 6
        for team, num_matches in sched.match_counts.items():
            if team in matchup.teams:
                assert num_matches == 1
            else:
                assert num_matches == 0
        for pair, counts in sched.pair_counts.items():
            duels, partnerships = counts
            if pair in matchup.duels:
                assert duels == 1
            else:
                assert duels == 0
            if pair in matchup.partnerships:
                assert partnerships == 1
            else:
                assert partnerships == 0
    
    def test_remove_max_duel_candidates(self, generator18, output_path) -> None:
        """Remove candidates that would exceed maximum number of duels."""
        # Arrange
        output_mgr = fsched.OutputManager(output_path=output_path)
        sched = fsched.Schedule(generator18, output=output_mgr)
        sched.shuffle_candidates()
        sched.add_match(preemptively_remove_candidates=True)
        # Act
        nc_duels, nc_candidates = sched.remove_candidates_exceed_max_duels()
        # Assert
        assert len(nc_duels) == 9
        # Each team appears in 3 non-compliant duels.
        for team in sched[0].teams:
            team_duels = [team in pair for pair in nc_duels]
            assert len([result for result in team_duels if result]) == 3
        # Removed matchups contain at least one non-compliant duel.
        for matchup in nc_candidates[:10]:
            assert len(nc_duels & matchup.duels) > 0

    def test_remove_max_partnership_candidates(self, generator18, output_path) -> None:
        """Remove candidates that would exceed maximum number of partnerships."""
        # Arrange
        output_mgr = fsched.OutputManager(output_path=output_path)
        sched = fsched.Schedule(generator18, output=output_mgr)
        sched.shuffle_candidates()
        sched.add_match(preemptively_remove_candidates=True)
        # Act
        results = sched.remove_candidates_exceed_max_partnerships()
        nc_partnerships, nc_candidates = results
        # Assert
        assert len(nc_partnerships) == 6
        # Each team appears in 2 non-compliant partnerships.
        for team in sched[0].teams:
            team_duels = [team in pair for pair in nc_partnerships]
            assert len([result for result in team_duels if result]) == 2
        # Removed matchups contain at least one non-compliant partnerships.
        for matchup in nc_candidates[:10]:
            assert len(nc_partnerships & matchup.partnerships) > 0

    def test_quickly_add_match(self, output_path) -> None:
        """Add a matchup without preemptive removal."""
        # Act
        fsched.Schedule.analyze(24)


def test_generator(generator18) -> None:
    """Calculate all possible matchups."""
    # Assert
    assert generator18.num_teams == 18
    assert generator18.num_sides == generator18.calculate_quantity_sides(18)
    assert len(generator18) == generator18.calculate_quantity_candidates(18)

