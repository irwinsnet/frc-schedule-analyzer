"""Command line interface."""
import argparse
import pathlib

import frc_schedule_explorer as fsched


def build_parser():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "TEAMS",
        type=int,
        help="Number of teams at the competition."
    )
    parser.add_argument(
        "-o", "--output-path",
        type=pathlib.Path,
        help="Filesystem path that specifies where to write output files."
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Include more detail in program output."
    )
    parser.add_argument(
        "-m", "--matches-per-team",
        type=int,
        default=12,
        help="Number of matches per team. Default: 12."
    )
    parser.add_argument(
        "-p", "--max-partnerships",
        type=int,
        default=1,
        help="Maximum number of identical partnerships. Default: 1."
    )
    parser.add_argument(
        "-d", "--max-duels",
        type=int,
        default=1,
        help="Maximum number of identical duels. Default: 1."
    )
    parser.add_argument(
        "-t", "--min-turnaround",
        type=int,
        default=1,
        help="Minimum number of matches before a team can be rescheduled. Default: 1."
    )
    parser.add_argument(
        "--preemptive",
        action="store_true",
        help="Preemptively remove noncompliant candidates. Warning: SLOW!"
    )
    parser.add_argument(
        "-n", "--num_matches",
        type=int,
        help="The number of matchups to be scheduled. Defaults to a full schedule."
    )
    parser.add_argument(
        "--reps",
        type=int,
        default=1,
        help="Number of replications to run."
    )
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    print(args)
    fsched.Schedule.analyze(
        num_teams=args.TEAMS,
        output_path=args.output_path,
        verbose=args.verbose,
        matches_per_team=args.matches_per_team,
        min_turnaround=args.min_turnaround,
        max_duels=args.max_duels,
        max_partnerships=args.max_partnerships,
        preemptive=args.preemptive,
        num_matches=args.num_matches,
        reps=args.reps
    )

    