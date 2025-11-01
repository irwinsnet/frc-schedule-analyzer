"""Analyze FRC match scheduling possibilities."""

import datetime
import itertools
import logging
import math
import pathlib
import pickle
import random
from typing import Any, Optional

import tqdm

import frc_schedule_explorer as fsched


logger = logging.getLogger("frc_schedule_explorer")


class Schedule:
    """A match schedule for an FRC competition."""

    sched: list[fsched.Matchup]
    """Match schedule."""
    candidates: list[fsched.Matchup]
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
    output: fsched.OutputManager
    """An object that manages screen and filesystem outputs."""

    def __init__(
        self,
        all_matchups: fsched.CandidateGenerator,
        matches_per_team: int = 12,
        min_turnaround: int = 1,
        max_duels: int = 1,
        max_partnerships: int = 1,
        output: Optional[fsched.OutputManager] = None,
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
        self.output_manager = fsched.OutputManager() if output is None else output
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
    
    def __getitem__(self, index) -> fsched.Matchup:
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
        
    def _update_counts(self, matchup: fsched.Matchup) -> None:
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

    def _get_compliant_candidate(self) -> tuple[Optional[fsched.Matchup], int]:
        """Get a candidate that adheres scheduling policy.

        Return None if there are no remaining compliant matches.
        """
        turnaround_violators: list[fsched.Matchup] = []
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

    def _violates_turnaround(self, candidate: fsched.Matchup) -> bool:
        """Match violates turnaround rule."""
        return len(self.min_turnaround_teams & candidate.teams) > 0

    def _violates_policy(self, candidate: fsched.Matchup) -> bool:
        """Match violates scheduling policy (except for turnaround rule)."""
        return any([
            self._exceeds_max_matches(candidate),
            self._exceeds_max_duels(candidate),
            self._exceeds_max_partnerships(candidate)
        ])

    def _exceeds_max_matches(self, candidate: fsched.Matchup) -> bool:
        """Return True if one or more teams at max number of matches."""
        return len(candidate.teams & self.teams_with_max_matches) > 0
    
    def _exceeds_max_duels(self, candidate: fsched.Matchup) -> bool:
        """Check if scheduling match would exceed max duel policy."""
        return len(self.duels_maxed_out & candidate.duels) > 0
    
    def _exceeds_max_partnerships(self, candidate: fsched.Matchup) -> bool:
        """Check if scheduling match would exceed max partnership policy."""
        return len(self.partnerships_maxed_out & candidate.partnerships) > 0

    def remove_candidates_exceed_max_team_matches(
        self
    ) -> tuple[set[int], list[fsched.Matchup]]:
        """Remove candidates for teams scheduled for max number of matches."""
        if len(self.teams_with_max_matches) == 0:
            logger.debug("No teams exceed max match count.")
            return set(), list()
        compliant_candidates: list[fsched.Matchup] = []
        noncompliant_candidates: list[fsched.Matchup] = []
        for candidate in tqdm.tqdm(self.candidates, mininterval=1):
            if self._exceeds_max_matches(candidate):
                noncompliant_candidates.append(candidate)
            else:
                compliant_candidates.append(candidate)
        self.candidates = compliant_candidates
        return self.teams_with_max_matches, noncompliant_candidates

    def remove_candidates_exceed_max_duels(
        self
    ) -> tuple[set[frozenset[int]], list[fsched.Matchup]]:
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
        compliant_candidates: list[fsched.Matchup] = []
        non_compliant_candidates: list[fsched.Matchup] = []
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
    ) -> tuple[set[frozenset[int]], list[fsched.Matchup]]:
        """Remove possible matches that exceed the max number of partnerships."""
        if len(self.partnerships_maxed_out) == 0:
            logger.debug("No partnerships exceed max count.")
            return set(), list()
        compliant_candidates: list[fsched.Matchup] = []
        non_compliant_candidates: list[fsched.Matchup] = []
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
    def stringify_matchup_list(matchups: list[fsched.Matchup]) -> list[str]:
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
        out = fsched.OutputManager(verbose, output_path)
        matchup_generator = fsched.CandidateGenerator()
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

