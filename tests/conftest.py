"""Each test starts with the environment of a terminal. An agent of shipit has a role and a push block, and the tests that it runs get both."""
import os

for name in [x for x in os.environ if x.startswith(("IRS_", "GIT_CONFIG_"))]:
    del os.environ[name]
