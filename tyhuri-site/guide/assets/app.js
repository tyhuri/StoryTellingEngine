/* AI Field Guide — Shared Client-Side Script (offline file:// safe) */
(() => {
  'use strict';

  function initNavSearch() {
    const search = document.getElementById('navsearch');
    if (!search) return;
    search.addEventListener('input', () => {
      const q = search.value.toLowerCase();
      document.querySelectorAll('nav details').forEach((d) => {
        let any = false;
        d.querySelectorAll('a').forEach((a) => {
          const show = a.innerText.toLowerCase().includes(q);
          a.style.display = show ? 'block' : 'none';
          if (show) any = true;
        });
        d.open = Boolean(q) && any;
        d.style.display = (!q || any) ? 'block' : 'none';
      });
    });
  }

  async function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      try {
        await navigator.clipboard.writeText(text);
        return true;
      } catch (error) {
        // Fall through to the legacy local-copy path.
      }
    }

    const field = document.createElement('textarea');
    field.value = text;
    field.setAttribute('readonly', '');
    field.style.position = 'fixed';
    field.style.opacity = '0';
    field.style.pointerEvents = 'none';
    document.body.appendChild(field);
    field.select();
    field.setSelectionRange(0, field.value.length);
    let copied = false;
    try {
      copied = document.execCommand('copy');
    } catch (error) {
      copied = false;
    }
    field.remove();
    return copied;
  }

  function initCopyButtons() {
    document.querySelectorAll('button.copy[data-copy]').forEach((button) => {
      button.addEventListener('click', async () => {
        const target = document.getElementById(button.dataset.copy);
        if (!target) {
          button.textContent = 'Target missing';
          return;
        }
        const originalLabel = button.dataset.originalLabel || button.textContent.trim() || 'Copy';
        button.dataset.originalLabel = originalLabel;
        const copied = await copyText(target.innerText || target.textContent || '');
        button.textContent = copied ? 'Copied ✓' : 'Select and copy';
        window.setTimeout(() => {
          button.textContent = originalLabel;
        }, 1600);
      });
    });
  }

  function initTabs() {
    document.querySelectorAll('[role="tablist"]').forEach((tablist) => {
      const tabs = Array.from(tablist.querySelectorAll('[role="tab"]'));
      if (!tabs.length) return;

      const activate = (selectedTab, moveFocus = false) => {
        tabs.forEach((tab) => {
          const selected = tab === selectedTab;
          tab.setAttribute('aria-selected', String(selected));
          tab.setAttribute('tabindex', selected ? '0' : '-1');
          tab.classList.toggle('active', selected);
          const panel = document.getElementById(tab.getAttribute('aria-controls'));
          if (panel) {
            panel.hidden = !selected;
            panel.classList.toggle('show', selected);
          }
        });
        if (moveFocus) selectedTab.focus();
      };

      tabs.forEach((tab, index) => {
        tab.addEventListener('click', () => activate(tab));
        tab.addEventListener('keydown', (event) => {
          let nextIndex = index;
          if (event.key === 'ArrowRight') nextIndex = (index + 1) % tabs.length;
          else if (event.key === 'ArrowLeft') nextIndex = (index - 1 + tabs.length) % tabs.length;
          else if (event.key === 'Home') nextIndex = 0;
          else if (event.key === 'End') nextIndex = tabs.length - 1;
          else return;

          event.preventDefault();
          activate(tabs[nextIndex], true);
        });
      });
    });
  }

  function initLab() {
    const goal = document.getElementById('goal');
    const access = document.getElementById('access');
    const risk = document.getElementById('risk');
    const answer = document.getElementById('answer');
    const recommend = document.getElementById('recommend');
    const reset = document.getElementById('reset');
    const build = document.getElementById('build');
    const brief = document.getElementById('brief');
    const copyBrief = document.getElementById('copyBrief');
    if (!goal || !access || !risk || !answer || !recommend) return;

    recommend.addEventListener('click', () => {
      let route;
      let reason;
      if (access.value === 'repo' || goal.value === 'code') {
        route = 'Codex';
        reason = 'The task needs repository, terminal, code or test access.';
      } else if (access.value === 'desktop' || goal.value === 'local') {
        route = 'Work with desktop / Computer Use';
        reason = 'The task needs interaction with local applications or the desktop.';
      } else if (access.value === 'files') {
        route = 'Work';
        reason = 'The task needs multi-step file, browser or connected-app work.';
      } else if (access.value === 'web' || goal.value === 'research') {
        route = 'Work / Deep Research';
        reason = 'The task needs current sources and structured research.';
      } else if (goal.value === 'artifact') {
        route = 'Work';
        reason = 'The main outcome is a finished document or other deliverable.';
      } else if (goal.value === 'monitor') {
        route = 'Scheduled task / automation';
        reason = 'A recurring check needs persistent scheduling, not a one-off chat.';
      } else {
        route = 'Chat';
        reason = 'The task is primarily reasoning, explanation, calculation or a decision.';
      }

      const caution = risk.value === 'high'
        ? '\nRisk control: start read-only, define approval gates, and require independent verification before external or irreversible actions.'
        : risk.value === 'medium'
          ? '\nRisk control: define the permitted changes and require a diff or change summary.'
          : '\nRisk control: verify important facts and calculations before relying on the result.';
      answer.textContent = 'Recommended starting point: ' + route + '\n' + reason + caution;
    });

    if (reset) {
      reset.addEventListener('click', () => {
        goal.value = 'reason';
        access.value = 'none';
        risk.value = 'low';
        answer.textContent = '';
      });
    }

    if (build && brief) {
      build.addEventListener('click', () => {
        const value = (id) => {
          const field = document.getElementById(id);
          return field && field.value.trim() ? field.value.trim() : '[not supplied]';
        };
        brief.textContent = [
          'PROJECT: ' + value('pname'),
          'OBJECTIVE: ' + value('objective'),
          'SOURCE OF TRUTH: ' + value('source'),
          'CONSTRAINTS: ' + value('constraints'),
          '',
          'EXECUTION CONTRACT',
          '- Inspect the current state and source of truth before making changes.',
          '- State assumptions and identify missing information.',
          '- Make the smallest reversible change that meets the objective.',
          '- Verify the result against explicit acceptance criteria.',
          '- Report files changed, tests run, actual results and remaining risks.',
        ].join('\n');
      });
    }

    if (copyBrief && brief) {
      copyBrief.addEventListener('click', async () => {
        const originalLabel = copyBrief.dataset.originalLabel || copyBrief.textContent.trim();
        copyBrief.dataset.originalLabel = originalLabel;
        const text = brief.innerText || brief.textContent || '';
        const copied = text.trim() && await copyText(text);
        copyBrief.textContent = copied ? 'Copied ✓' : 'Build a brief first';
        window.setTimeout(() => { copyBrief.textContent = originalLabel; }, 1600);
      });
    }
  }

  function initChecklist() {
    const checklist = document.getElementById('weekly');
    const bar = document.getElementById('weeklyBar');
    const progressText = document.getElementById('progressText');
    if (!checklist || !bar) return;

    const boxes = Array.from(checklist.querySelectorAll('input[type="checkbox"]'));
    const fill = bar.querySelector('span');
    const update = () => {
      const completed = boxes.filter((box) => box.checked).length;
      const total = boxes.length;
      const percent = total ? Math.round((completed / total) * 100) : 0;
      if (fill) fill.style.width = percent + '%';
      bar.setAttribute('aria-valuemax', String(total));
      bar.setAttribute('aria-valuenow', String(completed));
      bar.setAttribute('aria-valuetext', completed + ' of ' + total + ' tasks complete');
      if (progressText) progressText.textContent = completed + ' of ' + total + ' complete';
    };

    boxes.forEach((box) => box.addEventListener('change', update));
    update();
  }

  function initTooltips() {
    document.querySelectorAll('[data-tooltip]').forEach((card) => {
      const description = card.getAttribute('data-tooltip');
      if (!description) return;
      if (!card.hasAttribute('aria-description')) {
        card.setAttribute('aria-description', description);
      }

      const naturallyFocusable = card.matches('a, button, input, select, textarea, summary, [tabindex]');
      if (!naturallyFocusable) card.setAttribute('tabindex', '0');

      // Details cards receive the description on their visible summary as well.
      if (card.matches('details')) {
        const summary = card.querySelector('summary');
        if (summary && !summary.hasAttribute('aria-description')) {
          summary.setAttribute('aria-description', description);
        }
      }
    });
  }

  function initMobileNav() {
    const aside = document.querySelectorAll('aside')[0];
    const toggle = document.querySelectorAll('.nav-toggle')[0];
    const nav = document.getElementById('chapter-nav');
    if (!aside || !toggle || !nav) return;

    const setOpen = (open) => {
      aside.classList.toggle('nav-open', open);
      toggle.setAttribute('aria-expanded', String(open));
      toggle.textContent = open ? 'Close chapters' : 'Browse chapters';
    };

    toggle.addEventListener('click', () => {
      setOpen(toggle.getAttribute('aria-expanded') !== 'true');
    });
    nav.querySelectorAll('a').forEach((link) => {
      link.addEventListener('click', () => setOpen(false));
    });
  }

  function initCardMore() {
    document.querySelectorAll('.card-more').forEach((button) => {
      button.addEventListener('click', () => {
        const panel = button.nextElementSibling;
        if (!panel) return;
        const opening = panel.hidden;
        panel.hidden = !opening;
        button.setAttribute('aria-expanded', String(opening));
        button.textContent = opening ? 'Hide detail −' : 'Show practical detail +';
      });
    });
  }

  document.addEventListener('DOMContentLoaded', () => {
    initNavSearch();
    initCopyButtons();
    initTabs();
    initLab();
    initChecklist();
    initTooltips();
    initMobileNav();
    initCardMore();
  });
})();
