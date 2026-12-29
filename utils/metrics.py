"""Definitions shared by the notebooks, the maps and the dashboard."""

# UNHCR application types that include a person's first application. Appeals,
# court reviews and repeat applications are left out, as they count the same
# person again. 'Various' is nearly all of the data before 2006, so it is kept.
FIRST_TIME_TYPES = ('New', 'New and repeat', 'New and appeal', 'First and appeal', 'Various')

# Those types are not enough: UNHCR also files some appeals and repeat applications
# under them, mostly under 'Various'. The stage of the procedure shows which:
# administrative review, judicial review, repeat or reopened application.
LATER_STAGES = ('AR', 'JR', 'RA')


def first_time_applications(applications):
    """Only the rows that count first-time applications."""
    return applications[applications['Application Type'].isin(FIRST_TIME_TYPES)
                        & ~applications['Stage of Procedure'].isin(LATER_STAGES)]


def accepted(decisions):
    """People given protection, for each row: recognized refugees plus those given a
    weaker status (complementary protection)."""
    return decisions['Recognized'] + decisions['Complementary Protection']


def recognition_rate(decisions, by):
    """Recognized as a percentage of all decisions, for each group in `by`.

    'Total Decided' includes rejected and otherwise closed cases, and decisions
    at every stage (first instance, appeal, review).
    """
    totals = decisions.groupby(by)[['Recognized', 'Total Decided']].sum()
    decided = totals['Total Decided'].where(totals['Total Decided'] > 0)
    return (totals['Recognized'] / decided * 100).rename('Recognition Rate')
