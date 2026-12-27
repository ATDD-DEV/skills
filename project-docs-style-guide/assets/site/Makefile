# The project's guides. Needs only Node (and Python for `make check`); nothing here touches the application.
# A guide is a folder named <name>_guide with a .vitepress/config.ts: a new one gets its commands by itself.
GUIDES := $(patsubst %_guide/.vitepress/config.ts,%,$(wildcard *_guide/.vitepress/config.ts))
BUILDS := $(GUIDES:%=build-%)
CHECKER := $(firstword $(wildcard ../.claude/skills/project-docs-style-guide/scripts/check_docs.py $(HOME)/.claude/skills/project-docs-style-guide/scripts/check_docs.py))

.DEFAULT_GOAL := help
.PHONY: help start build check install clean $(GUIDES) $(BUILDS)

help:
	@echo "  make start         Open every guide (Ctrl+C stops them)"
	@for g in $(GUIDES); do printf '  make %-13s Open the %s guide\n' $$g $$g; done
	@echo "  make build         Build every guide into build/"
	@for g in $(GUIDES); do printf '  make %-13s Build the %s guide into build/%s_guide\n' build-$$g $$g $$g; done
	@echo "  make check         Find pages that the code has outgrown, and broken links"
	@echo "  make install       Install the packages (the other commands do it when needed)"
	@echo "  make clean         Delete the built sites and the packages"

start: node_modules
	@$(MAKE) --no-print-directory -j $(words $(GUIDES)) $(GUIDES)

$(GUIDES): node_modules
	npx vitepress dev $@_guide

build: $(BUILDS)

$(BUILDS): build-%: node_modules
	npx vitepress build $*_guide
	@echo "Built: $(CURDIR)/build/$*_guide"

check:
	@test -n "$(CHECKER)" || { echo "needs the project-docs-style-guide skill, in the project or in ~/.claude/skills"; exit 1; }
	@cd .. && bad=0; \
	python3 "$(abspath $(CHECKER))" $(GUIDES:%=$(notdir $(CURDIR))/%_guide) || bad=1; \
	echo "Links in all of $(notdir $(CURDIR))/:"; python3 "$(abspath $(CHECKER))" $(notdir $(CURDIR)) --links || bad=1; exit $$bad

install: node_modules

# Runs again only when the packages change
node_modules: package.json $(wildcard package-lock.json)
	@if [ -f package-lock.json ]; then npm ci --no-fund --no-audit; else npm install --no-fund --no-audit; fi
	@touch node_modules

clean:
	rm -rf node_modules build *_guide/.vitepress/cache
