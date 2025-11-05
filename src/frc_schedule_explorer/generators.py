"""Analyze FRC match scheduling possibilities."""

import itertools
import logging
import math
from typing import Optional

import numpy as np
import numpy.random
import tqdm

import frc_schedule_explorer as fsched


logger = logging.getLogger("frc_schedule_explorer")


class CandidateArray:
    """Generate all possible team matchups for a competition.

    Candidates are stored in a memory-efficient array.
    """

    teams: list[int]
    """List of teams at the competition, numbered sequentially."""
    sides: np.ndarray
    """All possible sides."""
    search_start: int
    """Index of the first row in the array that has not yet been searched."""
    seed: numpy.random.SeedSequence
    """Specifies the state of the random number generator."""
    _candidates: np.ndarray
    """All possible matchups."""
    _disable_progress_bar: bool
    """Don't show progress bars if True."""

    def __init__(self, seed: Optional[int] = None) -> None:
        """Set verbosity (amount of data output to screen) on initialization."""
        self.seed = numpy.random.SeedSequence(seed)
        self._disable_progress_bar = logger.level > logging.DEBUG
        self.search_start = 0

    @property
    def num_teams(self) -> int:
        """Number of FRC teams at the competition."""
        return len(self.teams)

    @property
    def num_sides(self) -> int:
        """Number of possible sides."""
        return self.sides.shape[0]

    def __len__(self) -> int:
        """Number of possible matchups."""
        return self._candidates.shape[0] - self.search_start
    
    def __getitem__(self, index: int) -> fsched.Matchup:
        """Extract a candidate."""
        return fsched.Matchup(
            self._candidates[index + self.search_start, :3].tolist(),
            self._candidates[index + self.search_start, 3:].tolist()
        )
    
    def swap(self, i: int, j: int) -> None:
        """Swap two rows of the candidate array. Indexes relative to scan start."""
        i += self.search_start
        j += self.search_start
        self._candidates[[i, j]] = self._candidates[[j, i]]

    def advance_search(self, steps: int) -> None:
        """Advance the search starting location."""
        self.search_start += steps
        
    @staticmethod
    def calculate_quantity_sides(num_teams: int) -> int:
        """Calculate the total number of possible sides.

        This method is for testing and explanatory purposes. The combinatoric
        methods from the itertools package will generate the correct number of
        sides.
        
        A side is a set of three teams. If N := number of teams, and there are
        x teams on a side (x will always be 3), then
        number of sides = N! / (N-x)! / x!
        """
        return (
            math.factorial(num_teams) // math.factorial(num_teams - 3) // 6
        )

    @classmethod
    def calculate_quantity_candidates(cls, num_teams: int) -> int:
        """Calculate total number of possible matchups.

        This method is for testing and explanatory purposes. The combinatoric
        methods from the itertools package will generate the correct number of
        sides.

        If S(N) := number of possible sides when there are N teams and
        x := number of teams on a side (x will always be 3), then:
        number of candidates = S(N) * S(N-x) / 2!

        Note: The value 2 comes from their being 2 sides in a matchup. 2! is
        the total number of permutations of 2 items.
        """
        return (
            cls.calculate_quantity_sides(num_teams) *
            cls.calculate_quantity_sides(num_teams - 3) //
            2
        )

    def generate_matchups(self, num_teams: int) -> None:
        """Generate the matchups list, containing all possible pairs of sides."""
        self._generate_sides(num_teams)
        logger.debug("Generating all possible matchups. Teams: %s", self.num_teams)
        self._candidates = np.zeros(
            (self.calculate_quantity_candidates(num_teams), 6), dtype=np.uint8)
        i = 0
        with tqdm.tqdm(total=len(self), disable=False, mininterval=2) as pbar:
            for pair in itertools.combinations(self.sides, 2):
                side_a = frozenset(pair[0])
                side_b = frozenset(pair[1])
                if len(side_a & side_b) == 0:
                    self._candidates[i] = np.concatenate(pair)
                    i += 1
                    pbar.update()
        logger.debug("Matchups Generated: %s", len(self))

    def _generate_sides(self, num_teams: int) -> None:
        """Generate all possible sides."""
        if num_teams < 6:
            raise ValueError("Not enough teams")
        self.sides = np.zeros(
            (self.calculate_quantity_sides(num_teams), 3), dtype=np.uint8)
        self.teams = list(range(1, num_teams + 1))
        for i, teams3 in enumerate(itertools.combinations(self.teams, 3)):
            self.sides[i] = teams3

    def shuffle(self) -> None:
        """Randomly reorder the candidates."""
        logger.info("Shuffling Candidates. Seed: %s", self.seed.entropy)
        rng = np.random.default_rng(self.seed)
        rng.shuffle(self._candidates, axis=0)
