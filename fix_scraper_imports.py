with open("src/integrations/dealdriven_scraper.py", "r") as f:
    content = f.read()

content = content.replace("import scourgify", "from scourgify.normalize import normalize_address_record\nfrom scourgify.exceptions import ScourgifyError")
content = content.replace("scourgify.normalize_address_record", "normalize_address_record")

with open("src/integrations/dealdriven_scraper.py", "w") as f:
    f.write(content)
