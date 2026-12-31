"""Offline diagnostics, independent of the V5 field protocol."""


def limits():
    return dict(qualification="blocked", serving_enabled=False,
                unmeasured=["N-S", "N-C", "P-S", "P-C", "physical_device_accuracy",
                            "population_false_link_rate", "controlled_network_change",
                            "long_term_persistence", "identical_handset_discrimination"])
