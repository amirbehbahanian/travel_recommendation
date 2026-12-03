from trip_agent.agent import party_summary


def test_party_summary_states_who_the_trip_is_for():
    assert party_summary(1, []) == "Planned for 1 adult."
    assert party_summary(2, []) == "Planned for 2 adults."
    assert party_summary(2, [6, 9]) == "Planned for 2 adults and 2 children (ages 6, 9)."
    assert party_summary(1, [4]) == "Planned for 1 adult and 1 child (age 4)."
