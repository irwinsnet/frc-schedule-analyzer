"""Analyze FRC match scheduling possibilities."""

import copy
import csv
import datetime
import itertools
import logging
import math
import pathlib
import pickle
import random
import sys
from typing import Any, Optional, Sequence

import tqdm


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


class CandidateGenerator:
    """Generate all possible team matchups for a competition.

    A possible matchup that could be added to the schedule is called a
    candidate.

    The teams property lists the teams at the competition.
    Teams are numbered sequentially starting at 1.
    """

    teams: list[int]
    """List of teams at the competition, numbered sequentially."""
    sides: list[frozenset[int]]
    """All possible sides."""
    _candidates: list[Matchup]
    """All possible matchups."""
    _disable_progress_bar: bool
    """Don't show progress bars if True."""

    def __init__(self):
        """Set verbosity (amount of data output to screen) on initialization."""
        self._disable_progress_bar = logger.level > logging.DEBUG

    @property
    def num_teams(self) -> int:
        """Number of FRC teams at the competition."""
        return len(self.teams)

    @property
    def num_sides(self) -> int:
        """Number of possible sides."""
        return len(self.sides)

    def __len__(self) -> int:
        """Number of possible matchups."""
        return len(self._candidates)
    
    def __getitem__(self, index: int) -> Matchup:
        """Extract a candidate."""
        return self._candidates[index]
    
    def generate_matchups(self, num_teams: int) -> None:
        """Generate the matchups list, containing all possible pairs of sides."""
        self._generate_sides(num_teams)
        logger.debug("Generating all possible matchups. Teams: %s", self.num_teams)
        self._candidates = [
            Matchup(pair[0], pair[1], check_input=False)
            for pair in tqdm.tqdm(
                itertools.combinations(self.sides, 2),
                mininterval=2.0,
                disable=self._disable_progress_bar
            )
        ]
        logger.debug("Matchups Generated: %s", len(self))
        logger.debug("Removing matchups with same team on both sides.")
        self._candidates = list(filter(lambda m: m.no_duplicate_teams(), self._candidates))
        logger.info("Compliant Matchups Generated: %s", len(self))

    def _generate_sides(self, num_teams: int) -> None:
        """Generate all possible sides."""
        if num_teams < 6:
            raise ValueError("Not enough teams")
        self.teams = list(range(1, num_teams + 1))
        self.sides = [
            frozenset(teams3) for teams3 in itertools.combinations(self.teams, 3)
        ]

    def copy_all_matchups(self) -> list[Matchup]:
        """Copy and return the list of all possible matchups."""
        return copy.copy(self._candidates)
    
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


class Schedule:
    """A match schedule for an FRC competition."""

    sched: list[Matchup]
    """Match schedule."""
    candidates: list[Matchup]
    """All possible compliant matchups for unscheduled matches."""
    min_turnaround: int
    """Minimum difference between subsequent matches for a single team."""
    max_duels: int
    """Maximum number of times a pair of teams can oppose each other."""
    max_partnerships: int
    """Maximum number of times two teams can be on the same side."""
    matches_per_team: int
    """Number of qualification matches that each team will play in."""
    match_counts: dict[int, int]
    """Number of scheduled matches (value) for each team (key)."""
    pair_counts: dict[frozenset[int], list[int]]
    """Number of duels and partnerships for every pair of teams.
    
    Key: pair of teams as a two-length frozenset.
    Value: two-element list with number of duels (1st) and partnerships (2nd).
    """
    teams_with_max_matches: set[int]
    """Teams that have had all their matches scheduled."""
    teams_with_short_turnaround: set[int]
    """Teams in a matchup within the previous `min_turnaround` matches."""
    duels_maxed_out: set[frozenset[int]]
    """Pairs of teams that have reached the maximum number of duels."""
    partnerships_maxed_out: set[frozenset[int]]
    """Pairs of teams that have reached the maximum number of partnerships."""
    seed_path: Optional[pathlib.Path]
    """Path to file with random state (see random package in standard library)."""
    output: "OutputManager"
    """An object that manages screen and filesystem outputs."""

    def __init__(
        self,
        all_matchups: CandidateGenerator,
        matches_per_team: int = 12,
        min_turnaround: int = 1,
        max_duels: int = 1,
        max_partnerships: int = 1,
        output: Optional["OutputManager"] = None,
        seed_path: Optional[pathlib.Path] = None
    ) -> None:
        """Initialize all possible matches."""
        self._num_teams = len(all_matchups.teams)
        self.candidates = all_matchups.copy_all_matchups()
        self.matches_per_team = matches_per_team
        self.min_turnaround = min_turnaround
        self.max_duels = max_duels
        self.max_partnerships = max_partnerships
        self.sched = []
        self.match_counts = {team: 0 for team in all_matchups.teams}
        self.pair_counts = {
            frozenset(pair): [0, 0]
            for pair in itertools.combinations(all_matchups.teams, 2)
        }
        self.output_manager = OutputManager() if output is None else output
        self.seed_path = seed_path
        self.teams_with_max_matches = set()
        self.duels_maxed_out = set()
        self.partnerships_maxed_out = set()
        self.min_turnaround_teams = set()
        self.output_manager.write_to_csv(
            -1, self._num_teams, self.min_turnaround, self.max_duels,
            self.max_partnerships, self.matches_per_team)
        self.output_manager.write_to_csv(
            0, "", self.len_candidates
        )

    @property
    def num_teams(self) -> int:
        """Number of teams at the competition."""
        return self._num_teams

    def shuffle_candidates(self) -> None:
        """Randomly shuffle possible matches."""
        if isinstance(self.seed_path, pathlib.Path) and self.seed_path.is_file():
            with open(self.seed_path, "rb") as seedfile:
                random_state: tuple[Any, ...] = pickle.load(seedfile)
                random.setstate(random_state)
        logger.debug("Randomly shuffling matches...")
        random.shuffle(self.candidates)
        logger.info("Shuffled matches.")

    def __len__(self) -> int:
        """Number of matches on schedule."""
        return len(self.sched)
    
    def __getitem__(self, index) -> Matchup:
        """Retrive a scheduled matchup."""
        return self.sched[index]

    @property
    def len_candidates(self) -> int:
        """Number of matches that are still possible."""
        return len(self.candidates)

    def add_match(self, preemptively_remove_candidates: bool = False) -> bool:
        """Add a match to the schedule.

        The `preemptively_remove_candidates` argument should normally be False.
        Setting it to True causes the entire candidate list to be scanned for
        noncompliant matchups after adding a matchup to the schedule. The
        benefit of this behavior is that we can see exactly how many matches
        have become noncompliant due to violating duel, partnership, or match
        count policies. However, it slows down computations by a huge factor.
        Set this argument to False when analyzing schedules with a large number
        of teams or when running several replications on a schedule.

        Args:
            preemptively_remove_candidates: Scan the entire list of candidates
                after adding a matchup and remove all matchups that have become
                non-compliant.
        
        Return True if a compliant candidate was found. Otherwise return False.
        """
        candidate, num_discarded_candidates = self._get_compliant_candidate()
        if candidate is None:
            logger.info("There are no remaining compliant candidates.")
            logger.info("Candidates remaining: %s", self.len_candidates)
            logger.info("Match Schedule: %s", str(self))
            logger.info("Match Counts: %s", self.match_counts)
            return False
        self.sched.append(candidate)
        self._update_counts(candidate)
        max_matches: list[Any] = []
        max_duels: list[Any] = []
        max_partnerships: list[Any] = []
        if not preemptively_remove_candidates:
            self.output_manager.write_to_csv(
                len(self),
                str(candidate),
                self.len_candidates,
                -num_discarded_candidates,
                "",
                ""
            )
            return True
        _, max_matches = self.remove_candidates_exceed_max_team_matches()
        _, max_duels = self.remove_candidates_exceed_max_duels()
        _, max_partnerships = self.remove_candidates_exceed_max_partnerships()
        logger.info("Added match: %s", candidate.matchup)
        self.output_manager.write_to_csv(
            len(self),
            str(candidate),
            self.len_candidates,
            -len(max_duels),
            -len(max_partnerships),
            -len(max_matches)
        )
        return True
        
    def _update_counts(self, matchup: Matchup) -> None:
        """Update team match, duel, and partnership counts.
        
        Also update sets of teams, duels, and partnerships that  no longer
        comply with scheduling policy.
        """
        for team in matchup.teams:
            self.match_counts[team] += 1
            if self.match_counts[team] == self.matches_per_team:
                self.teams_with_max_matches.add(team)
        for duel in matchup.duels:
            self.pair_counts[duel][0] += 1
            if self.pair_counts[duel][0] == self.max_duels:
                self.duels_maxed_out.add(duel)
        for partnership in matchup.partnerships:
            self.pair_counts[partnership][1] += 1
            if self.pair_counts[partnership][1] == self.max_partnerships:
                self.partnerships_maxed_out.add(partnership)
        self.min_turnaround_teams = set()
        for matchup in self.sched[-self.min_turnaround :]:
            self.min_turnaround_teams = self.min_turnaround_teams | matchup.teams

    def _get_compliant_candidate(self) -> tuple[Optional[Matchup], int]:
        """Get a candidate that adheres scheduling policy.

        Return None if there are no remaining compliant matches.
        """
        turnaround_violators: list[Matchup] = []
        num_discarded_candidates = 0
        candidate = None
        while True:
            try:
                candidate = self.candidates.pop()
            except IndexError:
                logger.info("No compliant candidates remain.")
                break
            if self._violates_policy(candidate):
                num_discarded_candidates += 1
                continue
            if self._violates_turnaround(candidate):
                turnaround_violators.append(candidate)
                continue
            break
        logger.debug("Discarded %s noncompliant candidates.", num_discarded_candidates)
        logger.debug("Passed over %s turnaround violators.", len(turnaround_violators))
        self.candidates.extend(turnaround_violators)
        return candidate, num_discarded_candidates

    def _violates_turnaround(self, candidate: Matchup) -> bool:
        """Match violates turnaround rule."""
        return len(self.min_turnaround_teams & candidate.teams) > 0

    def _violates_policy(self, candidate: Matchup) -> bool:
        """Match violates scheduling policy (except for turnaround rule)."""
        return any([
            self._exceeds_max_matches(candidate),
            self._exceeds_max_duels(candidate),
            self._exceeds_max_partnerships(candidate)
        ])

    def _exceeds_max_matches(self, candidate: Matchup) -> bool:
        """Return True if one or more teams at max number of matches."""
        return len(candidate.teams & self.teams_with_max_matches) > 0
    
    def _exceeds_max_duels(self, candidate: Matchup) -> bool:
        """Check if scheduling match would exceed max duel policy."""
        return len(self.duels_maxed_out & candidate.duels) > 0
    
    def _exceeds_max_partnerships(self, candidate: Matchup) -> bool:
        """Check if scheduling match would exceed max partnership policy."""
        return len(self.partnerships_maxed_out & candidate.partnerships) > 0

    def remove_candidates_exceed_max_team_matches(
        self
    ) -> tuple[set[int], list[Matchup]]:
        """Remove candidates for teams scheduled for max number of matches."""
        if len(self.teams_with_max_matches) == 0:
            logger.debug("No teams exceed max match count.")
            return set(), list()
        compliant_candidates: list[Matchup] = []
        noncompliant_candidates: list[Matchup] = []
        for candidate in tqdm.tqdm(self.candidates, mininterval=1):
            if self._exceeds_max_matches(candidate):
                noncompliant_candidates.append(candidate)
            else:
                compliant_candidates.append(candidate)
        self.candidates = compliant_candidates
        return self.teams_with_max_matches, noncompliant_candidates

    def remove_candidates_exceed_max_duels(
        self
    ) -> tuple[set[frozenset[int]], list[Matchup]]:
        """Remove candidates with duels that exceed the max duels limit.
        
        Returns:
        For testing purposes, returns a tuple with two elements:
        1. A frozenset of duels where the maximum number of occurrences are
           already scheduled.
        2. A list of non-compliant candidates that were removed from the
           eligible candidates list.
        """
        if len(self.duels_maxed_out) == 0:
            logger.debug("No duels exceed max count.")
            return set(), list()
        compliant_candidates: list[Matchup] = []
        non_compliant_candidates: list[Matchup] = []
        logger.debug("Removing matches with repeated duels.")
        logger.debug(f"Starting with {self.len_candidates:,} matches.")
        for candidate in tqdm.tqdm(self.candidates, mininterval=1):
            if self._exceeds_max_duels(candidate):
                non_compliant_candidates.append(candidate)
            else:
                compliant_candidates.append(candidate)
        self.candidates = compliant_candidates
        logger.debug(f"Ending with {self.len_candidates:,} matches.")
        return self.duels_maxed_out, non_compliant_candidates

    def remove_candidates_exceed_max_partnerships(
        self
    ) -> tuple[set[frozenset[int]], list[Matchup]]:
        """Remove possible matches that exceed the max number of partnerships."""
        if len(self.partnerships_maxed_out) == 0:
            logger.debug("No partnerships exceed max count.")
            return set(), list()
        compliant_candidates: list[Matchup] = []
        non_compliant_candidates: list[Matchup] = []
        logger.debug("Removing matches with repeated partnerships.")
        logger.debug(f"Starting with {self.len_candidates:,} matches.")
        for candidate in tqdm.tqdm(self.candidates, mininterval=1):
            if self._exceeds_max_partnerships(candidate):
                non_compliant_candidates.append(candidate)
            else:
                compliant_candidates.append(candidate)
        self.candidates = compliant_candidates
        logger.debug(f"Ending with {self.len_candidates:,} matches.")
        return self.partnerships_maxed_out, non_compliant_candidates

    def __str__(self) -> str:
        """String representation."""
        return "\n".join(
            [f"{num + 1:<4}: {str(mch)}" for num, mch in enumerate(self.sched)]
        )
    
    @staticmethod
    def stringify_matchup_list(matchups: list[Matchup]) -> list[str]:
        """Return a list of matchups as strings."""
        return [f"{{{str(matchup)}}}" for matchup in matchups]

    @staticmethod
    def analyze(
        num_teams: int,
        output_path: Optional[pathlib.Path] = None,
        verbose: bool=False,
        matches_per_team: int = 12,
        min_turnaround: int = 1,
        max_duels: int = 1,
        max_partnerships: int = 1,
        preemptive: bool = False,
        num_matches: Optional[int] = None,
        reps: int = 1
    ) -> None:
        """Run the schedule analyzer."""
        out = OutputManager(verbose, output_path)
        matchup_generator = CandidateGenerator()
        matchup_generator.generate_matchups(num_teams)
        sched = Schedule(
            matchup_generator,
            matches_per_team=matches_per_team,
            min_turnaround=min_turnaround,
            max_duels=max_duels,
            max_partnerships=max_partnerships,
            output=out
        )
        if num_matches is None:
            num_matches = math.ceil(num_teams * matches_per_team / 6)
        current_time = datetime.datetime.now()
        logger.info(current_time.isoformat())
        sched.shuffle_candidates()
        for match_num in range(1, num_matches + 1):
            if not sched.add_match(preemptive):
                break
            logger.debug(f"{match_num:<5}:  {sched.sched[-1]}")
            logger.debug(f"\tCandidates Remaining: {sched.len_candidates}")
            print()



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

    def _save_seed(self) -> None:
        """Save the random generator seed to a file."""
        with open(self.seedpath, "wb") as seedfile:
            pickle.dump(random.getstate(), seedfile, protocol=pickle.HIGHEST_PROTOCOL)

    def _initialize_csv(self) -> None:
        """Create a CSV file and write the header."""
        csv_fields = [
            "match_number", "matchup", "candidates", "duels", "partnerships", "counts"]
        with open(self.csvfile, "w", newline="") as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(csv_fields)

    def write_to_csv(
        self,
        match_number: int,
        matchup: int | str = "",
        compliant_candidates: int | str = "",
        removed_for_duels: int | str = "",
        removed_for_partnerships: int | str = "",
        removed_for_match_counts: int | str = ""
    ) -> None:
        """Write a record to a CSV file."""
        with open(self.csvfile, "a", newline="") as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow([
                match_number, matchup, compliant_candidates,
                removed_for_duels, removed_for_partnerships, removed_for_match_counts
            ])
                

