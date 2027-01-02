"""The code that runs the rules of each service with a build basis. It answers the test cases and checks other systems' sums."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from . import adapted_teaching, alcohol_licence, building_case, care_home_fees, complaint, disabled_parking, fees, financial_support, home_help_fees, introduction_programme, kindergarten_place, personal_assistance, school_environment, school_transport, sfo_fees

ENGINES = {
    "service_type:redusert-foreldrebetaling-i-barnehage": fees,
    "service_type:redusert-foreldrebetaling-i-sfo": sfo_fees,
    "service_type:plass-i-sykehjem": care_home_fees,
    "service_type:helse-og-omsorgstjenester-i-hjemmet": home_help_fees,
    "service_type:skjenkebevilling": alcohol_licence,
    "service_type:barnehageplass": kindergarten_place,
    "service_type:byggesaksbehandling": building_case,
    "service_type:skoleskyss": school_transport,
    "service_type:klage-paa-vedtak": complaint,
    "service_type:oekonomisk-stoenad": financial_support,
    "service_type:trygt-og-godt-skolemiljoe": school_environment,
    "service_type:individuelt-tilrettelagt-opplaering": adapted_teaching,
    "service_type:brukerstyrt-personlig-assistanse": personal_assistance,
    "service_type:parkeringstillatelse-for-forflytningshemmede": disabled_parking,
    "service_type:introduksjonsprogram": introduction_programme,
}


def calculate(basis: Mapping[str, Any], kind: str, given: Mapping[str, Any]) -> dict[str, Any]:
    """The answer our own code gives to one calculation of a known kind."""
    return ENGINES[basis["service_type"]].answer(basis, {"id": kind, "kind": kind, "given": given})
