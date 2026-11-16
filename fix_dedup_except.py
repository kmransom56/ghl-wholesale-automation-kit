with open("src/integrations/dealdriven_scraper.py", "r") as f:
    content = f.read()

# Restore except Exception: in deduplicate_properties
# The second occurrence of `except (ValueError, ValidationError, KeyError, TypeError):`
parts = content.split("except (ValueError, ValidationError, KeyError, TypeError):")
if len(parts) == 3:
    content = parts[0] + "except (ValueError, ValidationError, KeyError, TypeError):" + parts[1] + "except Exception:" + parts[2]

with open("src/integrations/dealdriven_scraper.py", "w") as f:
    f.write(content)

