import re

def wrap_long_lines(filepath):
    import subprocess
    subprocess.run(["black", "-l", "79", filepath])

wrap_long_lines("src/integrations/dealdriven_scraper.py")
wrap_long_lines("tests/test_sequential_filters.py")
wrap_long_lines("tests/test_property_deduplication.py")

