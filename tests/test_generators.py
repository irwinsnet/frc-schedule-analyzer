"""Test candidate generators."""

import sys

import frc_schedule_explorer as fsched

class TestNumpyGenerator:
    """Generate matchup candidates."""

    def test_generate_candidates(self) -> None:
        """Generate matchup candidates."""
        # Arrange
        generator = fsched.CandidateGenerator()
        num_teams = 18
        # Act
        generator.generate_matchups(num_teams)
        # Assert
        assert generator.num_sides == generator.calculate_quantity_sides(num_teams)
        assert len(generator) == generator.calculate_quantity_candidates(num_teams)
        print()
        print("Candidates Size:", sys.getsizeof(generator._candidates))
        print(generator[0])
        print(generator[1])
        generator.shuffle_candidates()
        print(generator[0])
        print(generator[1])

