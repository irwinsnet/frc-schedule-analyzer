"""Analyze FRC match scheduling possibilities."""

import datetime
import itertools
import json
import logging
import math
import pathlib
from typing import Optional

import frc_schedule_explorer as fsched


logger = logging.getLogger("frc_schedule_explorer")


class Schedule:
    """A match schedule for an FRC competition."""

    sched: list[fsched.Matchup]
    """Match schedule."""
    candidates: fsched.CandidateArray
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
        candidates: fsched.CandidateArray,
        matches_per_team: int = 12,
        min_turnaround: int = 1,
        max_duels: int = 1,
        max_partnerships: int = 1,
        output: Optional[fsched.OutputManager] = None,
    ) -> None:
        """Initialize all possible matches."""
        self._num_teams = len(candidates.teams)
        self.candidates = candidates
        self.matches_per_team = matches_per_team
        self.min_turnaround = min_turnaround
        self.max_duels = max_duels
        self.max_partnerships = max_partnerships
        self.sched = []
        self.match_counts = {team: 0 for team in candidates.teams}
        self.pair_counts = {
            frozenset(pair): [0, 0]
            for pair in itertools.combinations(candidates.teams, 2)
        }
        self.output_manager = fsched.OutputManager() if output is None else output
        self.teams_with_max_matches = set()
        self.duels_maxed_out = set()
        self.partnerships_maxed_out = set()
        self.min_turnaround_teams = set()
        self.output_manager.write_to_csv(
            "set-parameters",
            match_number=self._num_teams,
            violated_turnaround=self.min_turnaround,
            exceeded_duels=self.max_duels,
            exceeded_partnerships=self.max_partnerships,
            exceeded_counts=self.matches_per_team)

    @property
    def num_teams(self) -> int:
        """Number of teams at the competition."""
        return self._num_teams

    def __len__(self) -> int:
        """Number of matches on schedule."""
        return len(self.sched)
    
    def __getitem__(self, index) -> fsched.Matchup:
        """Retrive a scheduled matchup."""
        return self.sched[index]
       
    def add_matchup(self) -> bool:
        """Add a matchup that adheres to the scheduling policy.

        Returns:
            True if a compliant matchup was found. False if candidate list
            was exhausted without finding a compliant matchup.
        """
        turnaround_violators: set[int] = set()
        max_matches_violated_quantity = 0
        max_duels_violated_quantity = 0
        max_partnerships_violated_quantity = 0
        search_index = 0
        while True:
            try:
                candidate = self.candidates[search_index]
            except IndexError:
                self.output_manager.write_to_csv(
                    "exhasted-candidates",
                    candidates_remaining=0,
                    violated_turnaround=len(turnaround_violators),
                    exceeded_counts=max_matches_violated_quantity,
                    exceeded_duels=max_duels_violated_quantity,
                    exceeded_partnerships=max_partnerships_violated_quantity
                )
                logger.info("Exhausted candidate list.")
                total_noncompliant = (
                    max_matches_violated_quantity + max_duels_violated_quantity +
                    max_partnerships_violated_quantity
                )
                logger.debug(
                    "Rejected for violating turnaround: %s, noncompliance: %s",
                    f"{len(turnaround_violators):,}",
                    f"{total_noncompliant:,}"
                )
                return False
            if self._violates_turnaround(candidate):
                turnaround_violators.add(search_index)
                search_index += 1
                continue
            if self._exceeds_max_matches(candidate):
                max_matches_violated_quantity += 1
                search_index += 1
                continue
            if self._exceeds_max_duels(candidate):
                max_duels_violated_quantity += 1
                search_index += 1
                continue
            if self._exceeds_max_partnerships(candidate):
                max_partnerships_violated_quantity += 1
                search_index += 1
                continue
            break
        self.sched.append(candidate)
        candidates_remaining = (
            len(self.candidates) - search_index + len(turnaround_violators) - 1
        )
        self.output_manager.write_to_csv(
            "added-match",
            match_number=len(self),
            matchup=candidate.to_json(),
            candidates_remaining=candidates_remaining,
            violated_turnaround=len(turnaround_violators),
            exceeded_counts=max_matches_violated_quantity,
            exceeded_duels=max_duels_violated_quantity,
            exceeded_partnerships=max_partnerships_violated_quantity
        )
        logger.debug("Added matchup: %s", str(candidate))
        logger.debug("Candidates remaining: %s", f"{len(self.candidates):,}")
        logger.debug(
            "Rejected for violating turnaround: %s, noncompliance: %s",
            len(turnaround_violators),
            max_matches_violated_quantity + max_duels_violated_quantity +
            max_partnerships_violated_quantity,
        )
        self._reorder_candidates_and_advance_start_for_next_search(
            search_index, turnaround_violators
        )
        self._update_counts(candidate)
        return True

    def _violates_turnaround(self, candidate: fsched.Matchup) -> bool:
        """Match violates turnaround rule."""
        return len(self.min_turnaround_teams & candidate.teams) > 0

    def _exceeds_max_matches(self, candidate: fsched.Matchup) -> bool:
        """Return True if one or more teams at max number of matches."""
        return len(candidate.teams & self.teams_with_max_matches) > 0
    
    def _exceeds_max_duels(self, candidate: fsched.Matchup) -> bool:
        """Check if scheduling match would exceed max duel policy."""
        return len(self.duels_maxed_out & candidate.duels) > 0
    
    def _exceeds_max_partnerships(self, candidate: fsched.Matchup) -> bool:
        """Check if scheduling match would exceed max partnership policy."""
        return len(self.partnerships_maxed_out & candidate.partnerships) > 0

    def _reorder_candidates_and_advance_start_for_next_search(
        self,
        search_index: int,
        turnaround_violators: set[int]
    ) -> None:
        """Swap noncompliant matches and turnaround violators.
        
        Swap all evaluated candidates such that the candidate array starts with
        the noncompliant candidates. Next comes the compliant candidate,
        followed by the turnaround violators.

        Finally, move the starting point for the next search to the first
        turnaround violator.

        For example, consider the following candidate array where 't' is a
        turnaround violator, 'nc' is a noncompliant match, and c is a compliant
        match:
            [t, nc, t, nc, c, ...]

        We want to reorder the candidate array like so:
            [nc, nc, c, t, t]
        Our candidate search should return c and the next search should start at
        position 3 (the first 't'). Noncompliant matches are eliminated from
        all future searches, but turnaround violators are eligible to be
        selected for a subsequent match. 
        """
        turnaround_violators_to_be_swapped = set(
            i for i in turnaround_violators
            if i < search_index - len(turnaround_violators)
        )
        i = search_index - 1
        while len(turnaround_violators_to_be_swapped) > 0 and i >= 0:
            if i not in turnaround_violators:
                j = turnaround_violators_to_be_swapped.pop()
                self.candidates.swap(i, j)
            i -= 1
        if len(turnaround_violators) > 0:
            self.candidates.swap(search_index, search_index - len(turnaround_violators))
        self.candidates.advance_search(search_index - len(turnaround_violators) + 1)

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
        self.output_manager.write_to_csv(
            "updated-counts",
            exceeded_duels=len(self.duels_maxed_out),
            exceeded_partnerships=len(self.partnerships_maxed_out),
            exceeded_counts=len(self.teams_with_max_matches),
            violated_turnaround=len(self.min_turnaround_teams)
        )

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
        num_matches: Optional[int] = None,
        reps: int = 1,
        seed: Optional[int] = None
    ) -> None:
        """Run the schedule analyzer."""
        out = fsched.OutputManager(verbose, output_path)
        candidates = fsched.CandidateArray(seed)
        candidates.generate_matchups(num_teams)
        out.write_to_csv(
            "generated-candidates",
            candidates_remaining=len(candidates)
        )
        candidates.shuffle()
        out.write_to_csv(
            "shuffled-candidates",
            matchup=json.dumps({"seed": candidates.seed.entropy})
        )
        sched = Schedule(
            candidates,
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
        for match_num in range(1, num_matches + 1):
            if not sched.add_matchup():
                break
            logger.debug(f"{match_num:<5}:  {sched.sched[-1]}")
            logger.debug(f"\tCandidates Remaining: {len(sched.candidates):,}")
            print()

