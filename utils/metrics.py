"""Definitions shared by the notebooks, the maps and the dashboard."""

# UNHCR application types that include a person's first application. Appeals,
# court reviews and repeat applications are left out, as they count the same
# person again. 'Various' is nearly all of the data before 2006, so it is kept.
FIRST_TIME_TYPES = ('New', 'New and repeat', 'New and appeal', 'First and appeal', 'Various')

# Those types are not enough: UNHCR also files some appeals and repeat applications
# under them, mostly under 'Various'. The stage of the procedure shows which:
# administrative review, judicial review, repeat or reopened application.
LATER_STAGES = ('AR', 'JR', 'RA')

# One of the two stages at which the US reports new applications. UNHCR files them as
# 'New', but as 'Appeal' in 2007 and 2010-2012. Real US appeals have the stage 'AR'.
US_NEW_STAGE = 'EO'

# In these years France has a row for repeat applications ('RA') that repeats the accepted
# people of its appeals row ('AR'): 563 and 566 in 2004, for example, and never a rejection.
# See D12 in DATA_NOTES.md.
FRANCE_REPEATED_YEARS = (2001, 2002, 2003, 2004, 2005, 2006, 2007, 2010)


def first_time_applications(applications):
    """Only the rows that count first-time applications."""
    kind, stage = applications['Application Type'], applications['Stage of Procedure']
    new_in_us = (kind == 'Appeal') & (stage == US_NEW_STAGE)
    return applications[(kind.isin(FIRST_TIME_TYPES) & ~stage.isin(LATER_STAGES)) | new_in_us]


def count_decisions_once(decisions):
    """Leave out the French rows that count successful appeals a second time."""
    repeated = ((decisions['Country of Asylum Code'] == 'FRA') & (decisions['Decision Type Code'] == 'RA')
                & decisions['Year'].isin(FRANCE_REPEATED_YEARS))
    return decisions[~repeated]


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
