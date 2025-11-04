"""Analyze FRC match scheduling possibilities."""

import csv
import datetime
import itertools
import json
import logging
import pathlib
import pickle
import random
import sys
from typing import Optional, Sequence


logger = logging.getLogger("frc_schedule_explorer")

SideType = Sequence[int] | frozenset[int] | set[int]


class Matchup:
    """An FRC match with two sides of three robots each.
    
    A side is a set of three teams. Sides are implemented as Python
    frozensets and they don't have alliance or station assignments. For example,
    the two alliances {R1: 1, R2: 2, R3: 3} and {B1: 3, B2: 1, B3: 2} map to the
    same side: {1, 2, 3}

    The two sides are represented internally as side_a and side_b, even though
    the order of sides is undefined. This makes it easier to generate duels and
    partnerships. We use the matchup attribute to compare Matchup objects for
    equality (see __eq__ method), because the matchup attribute disregards
    side order.
    """

    _side_a: frozenset[int]
    """A set of three teams."""
    _side_b: frozenset[int]
    """A set of three teams."""

    def __init__(self, side_a: SideType, side_b: SideType, check_input: bool = True):
        """Create a matchup from two sides of 3 teams each.
        
        Args:
            side_a, side_b: A sequence or set of three integers, where each
                integer represents a team.
            check_input: If True (default), raise an exception if input is
                invalid. Leave set to True if manually creating matchups.
                CandidateGenerator sets check_input to False because its
                algorithm guarantees valid input.
        
        Raises:
            ValueError if side inputs don't each have 3 teams or if the same
            team appears on both sides AND check_input is True.
        """

        if check_input:
            if len(side_a) != 3 or len(side_b) != 3:
                raise ValueError("Must be 3 teams on each side!")
            if len(set(side_a) & set(side_b)) != 0:
                raise ValueError("The same team cannot be on both sides!")
        self._side_a = frozenset(side_a)
        self._side_b = frozenset(side_b)

    @property
    def matchup(self) -> frozenset[frozenset[int]]:
        """A set of two sides, where each side is a set of 3 teams."""
        return frozenset([self._side_a, self._side_b])

    @property
    def teams(self) -> frozenset[int]:
        """All six teams assigned to a match."""
        return frozenset(self._side_a | self._side_b)

    @property
    def partnerships(self) -> frozenset[frozenset[int]]:
        """Pairs of teams assigned to the same side."""
        return frozenset(
            frozenset(frozenset(p1) for p1 in itertools.combinations(self._side_a, 2))
            | frozenset(frozenset(p2) for p2 in itertools.combinations(self._side_b, 2))
        )

    @property
    def duels(self) -> frozenset[frozenset[int]]:
        """Pairs of teams on opposite sides."""
        return frozenset(
            frozenset(d) for d in itertools.product(self._side_a, self._side_b)
        )

    def no_duplicate_teams(self) -> bool:
        """False if same team on both sides."""
        return len(self.teams) == 6

    def __str__(self) -> str:
        """String representation."""
        return f"{set(self._side_a)}, {set(self._side_b)}"
    
    def __eq__(self, other) -> bool:
        """Determine if this Matchup is identical to another Matchup."""
        if isinstance(other, Matchup):
            return self.matchup == other.matchup
        return NotImplemented
    
    def to_json(self) -> str:
        """Convert matchup to a JSON string."""
        return json.dumps([list(self._side_a), list(self._side_b)])


class OutputManager:
    """Manage screen and filesystem output."""

    verbose: bool
    """Show progress bars and provide copious natural language updates."""
    csvfile: pathlib.Path
    """Filesystem path to a tab-separated file with analysis results."""
    seedfile: pathlib.Path
    """Path to pickle file with random seed data used for shuffling candidates."""
    logfile: pathlib.Path
    """Filesystem path to additional log data generated in verbose mode."""

    def __init__(
        self,
        verbose: bool = False,
        output_path: Optional[pathlib.Path] = None
    ) -> None:
        """Set the verbosity and location of output files.
        
        Args:
            verbose: Display progress bars and additional natural-language
                updates if True (default).
            output_path:
                * If None: Output files are saved to the current working
                  working directory that start with "frc-schedx-" and contain
                  the current date and time.
                * If a path to a folder: Output files are saved to the specified
                  folder with the same filenames that are used if set to None.
                * If absolute path to a file: Output files are saved to the
                  specified location using the specified filename. Note that
                  the file extension is ignored. Files will be overwritten if
                  they already exist.
                * If relative path to a file: Same as if absolute path is used,
                  but location is relative to current working directory.
        """
        print("\n\nFRC Schedule Explorer...")
        self._set_output_file_paths(output_path)
        self._configure_logging(verbose)
        self._save_seed()
        self._initialize_csv()

    def _set_output_file_paths(self, output_path: Optional[pathlib.Path]) -> None:
        """Set output file paths."""
        if output_path is None or output_path.is_dir():
            filename = f"frc-schedx-{datetime.datetime.now().strftime("%Y%m%d_%H%M")}"
        else:
            filename = output_path.name        # Has filename suffix, if any
            output_path = output_path.parent   # Convert output_path to a folder path
        base_path = pathlib.Path.cwd() if output_path is None else output_path
        self.seedpath = (base_path / filename).with_suffix(".seed")
        self.csvfile = self.seedpath.with_suffix(".csv")
        self.logfile = self.seedpath.with_suffix(".log")

    def _configure_logging(self, verbose: bool) -> None:
        """Set log handlers and level."""
        self.verbose = verbose
        log_level = logging.DEBUG if verbose else logging.INFO
        logger.setLevel(log_level)
        logger.addHandler(logging.FileHandler(self.logfile))
        logger.addHandler(logging.StreamHandler(stream=sys.stdout))

    def _save_seed(self, seed: int) -> None:
        """Save the random generator seed to a file."""
        with open(self.seedpath, "wb") as seedfile:
            pickle.dump(random.getstate(), seedfile, protocol=pickle.HIGHEST_PROTOCOL)

    def _initialize_csv(self) -> None:
        """Create a CSV file and write the header."""
        csv_fields = [
            "action", "match_number", "matchup", "candidates_remaining",
            "violated_turnaround", "exceeded_counts",
            "exceeded_duels", "exceeded_partnerships"]
        with open(self.csvfile, "w", newline="") as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(csv_fields)

    def write_to_csv(
        self,
        action: str,
        match_number: int | str = "",
        matchup: int | str = "",
        candidates_remaining: int | str = "",
        violated_turnaround: int | str = "",
        exceeded_counts: int | str = "",
        exceeded_duels: int | str = "",
        exceeded_partnerships: int | str = "",
    ) -> None:
        """Write a record to a CSV file."""
        with open(self.csvfile, "a", newline="") as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow([
                action, match_number, matchup, candidates_remaining,
                violated_turnaround, exceeded_counts,
                exceeded_duels, exceeded_partnerships
            ])
                

