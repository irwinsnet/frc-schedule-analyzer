"""Command line interface."""
import argparse

import frc_schedule_explorer as fsched


def build_parser():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "TEAMS",
        type=int,
        help="Number of teams at the competition."
    )
    return parser


def analyze_schedule(num_teams):
    """Run the schedule analyzer."""
    matchup_generator = fsched.CandidateGenerator()
    matchup_generator.generate_matchups(num_teams)
    schedule = fsched.Schedule(matchup_generator)
    schedule.shuffle_candidates()
    match_num = 1
    while schedule.add_match():
        print(f"{match_num:<5}:  {schedule.sched[-1]}")
        print(f"\tCandidates Remaining: {schedule.len_candidates}")
        match_num += 1
        print()



def main():
    parser = build_parser()
    args = parser.parse_args()
    print(args)
    analyze_schedule(args.TEAMS)

    