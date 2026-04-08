"""Decision collectors for various data sources."""

from legalvecdb.collectors.base import BaseCollector
from legalvecdb.collectors.openlegaldata import OpenLegalDataCollector
from legalvecdb.collectors.commoncrawl import CommonCrawlCollector
from legalvecdb.collectors.manual import ManualCorpusCollector

__all__ = [
    "BaseCollector",
    "OpenLegalDataCollector", 
    "CommonCrawlCollector",
    "ManualCorpusCollector",
]
