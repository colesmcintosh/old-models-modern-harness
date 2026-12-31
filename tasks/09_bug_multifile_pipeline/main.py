import sys

from parser import parse_file
from stats import format_summary, summarize


def main(argv):
    records = parse_file(argv[1])
    print(format_summary(summarize(records)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
