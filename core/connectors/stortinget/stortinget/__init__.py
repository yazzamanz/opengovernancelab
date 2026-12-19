"""Stortinget connector: cases and decisions of one session from Stortinget's open data service.

The connector copies what Stortinget publishes. It turns the decision text
from markup into plain text, and it reads the chapter, post and amount out of
the tables of a budget decision. It links nothing.

The service does not say whether the government has followed up a request
(anmodningsvedtak). That is reported once a year in a white paper, not here.
"""

__version__ = "0.1.0"
