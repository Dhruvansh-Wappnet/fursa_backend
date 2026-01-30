(function () {
    'use strict';

    document.addEventListener('DOMContentLoaded', function () {
        // Elements
        const choiceTypeSelect = document.querySelector('#id_choice_type');
        const relatedTagsSelect = document.querySelector('#id_related_tags');
        const mapScript = document.querySelector('#choice-type-map');
        const initialChoiceScript = document.querySelector('#initial-choice-type');

        if (!relatedTagsSelect || !mapScript) {
            console.warn('Elements required for MasterChoice tag filtering not found (relatedTags or map).');
            return;
        }

        const choiceTypeMap = JSON.parse(mapScript.textContent);
        const initialChoiceId = initialChoiceScript ? JSON.parse(initialChoiceScript.textContent) : null;
        console.log('MasterChoice Tags: Map loaded', choiceTypeMap);

        // Cache all valid optgroups on load.
        // We will constantly detach/reattach these based on the state.
        const allOptgroups = Array.from(relatedTagsSelect.querySelectorAll('optgroup'));

        // Track last known value to detect changes via polling
        let lastChoiceTypeValue = choiceTypeSelect ? choiceTypeSelect.value : null;

        // Capture initial selection (from backend) to restore it after DOM manipulation
        const initialSelectedValues = Array.from(relatedTagsSelect.options)
            .filter(o => o.selected)
            .map(o => o.value);
        console.log('MasterChoice Tags: Initial selection', initialSelectedValues);

        function updateRelatedTags() {
            // Determine current selection ID
            let selectedId = null;

            if (choiceTypeSelect) {
                selectedId = choiceTypeSelect.value;
            } else if (initialChoiceId) {
                selectedId = initialChoiceId;
            }

            const selectedType = choiceTypeMap[selectedId] || '';
            // console.log('MasterChoice Tags: Update check', { selectedId, selectedType });

            // Capture CURRENT selection before we destroy DOM?
            // If we want to preserve user changes across type switches.
            // But usually changing type invalidates selection.
            // Let's at least ensure INITIAL selection is preserved if valid.
            const currentSelected = Array.from(relatedTagsSelect.options)
                .filter(o => o.selected).map(o => o.value);

            // Merge initial values if we are effectively in the 'initial' state?
            // Actually, simplest robust approach:
            // 1. Get List of desired values (current + initial).
            // 2. Remove groups.
            // 3. Add groups.
            // 4. Re-select any values from (1) that exist in DOM.

            // Note: Mixing Current and Initial might be tricky if user unselected something.
            // But since the main issue is "Initial load doesn't show selection", relying on initialSelectedValues for the restore step logic is safest for that bug.

            // Clear current list by detaching all known optgroups
            allOptgroups.forEach(g => g.remove());

            if (!selectedType) {
                // No valid type selected (e.g. initial Add state), keep empty.
                if (typeof django !== 'undefined' && django.jQuery) {
                    django.jQuery(relatedTagsSelect).trigger('change.select2');
                }
                return;
            }

            const isUserInterest = selectedType === 'user_interest';
            let visibleCount = 0;

            allOptgroups.forEach(group => {
                const label = group.label;
                let shouldShow = false;

                if (isUserInterest) {
                    if (label.includes('Volunteer') || label.includes('Learn') || label.includes('Event')) {
                        shouldShow = true;
                    }
                } else {
                    if (label.includes('User')) {
                        shouldShow = true;
                    }
                }

                if (shouldShow) {
                    relatedTagsSelect.appendChild(group);
                    visibleCount++;
                    group.disabled = false;
                } else {
                    // Implicitly hidden by not appending, but ensure disabled state.
                    group.disabled = true;
                }
            });

            // RESTORE SELECTION
            // If an option is currently in the DOM and was in currentSelected (or initial), select it.
            // We prioritize current selection (user edits), but fallback to initial if we just loaded.

            let valuesToSelect = currentSelected.length > 0 ? currentSelected : initialSelectedValues;

            // Note: If we just loaded, currentSelected should match initialSelectedValues.
            // But because we removed nodes, currentSelected might be empty if called sequentially?
            // No, updateRelatedTags called once.

            // Explicitly re-apply 'selected' property to options that match
            Array.from(relatedTagsSelect.options).forEach(opt => {
                if (valuesToSelect.includes(opt.value)) {
                    opt.selected = true;
                }
            });

            // Trigger change events specifically for Select2
            if (typeof django !== 'undefined' && django.jQuery) {
                // For Select2, we must pass the array of values to .val() to update UI
                const newValues = Array.from(relatedTagsSelect.options).filter(o => o.selected).map(o => o.value);
                django.jQuery(relatedTagsSelect).val(newValues).trigger('change.select2');
            }
        }

        function checkChoiceTypeChanged() {
            if (!choiceTypeSelect) return;
            const currentValue = choiceTypeSelect.value;
            if (currentValue !== lastChoiceTypeValue) {
                console.log('MasterChoice Tags: Value changed detected via polling/event', currentValue);
                lastChoiceTypeValue = currentValue;
                updateRelatedTags();
            }
        }

        // --- Initialization and Polling Strategy (Adopting patterns from sponsor_filter.js) ---

        // 1. Initial run
        updateRelatedTags();

        if (choiceTypeSelect) {
            // 2. Standard listeners
            choiceTypeSelect.addEventListener('change', checkChoiceTypeChanged);
            if (typeof django !== 'undefined' && django.jQuery) {
                django.jQuery(choiceTypeSelect).on('change', checkChoiceTypeChanged);
            }

            // 3. User interaction listeners (Catch clicks that might update value separately)
            choiceTypeSelect.addEventListener('click', function () { setTimeout(checkChoiceTypeChanged, 100); });
            if (choiceTypeSelect.parentNode) {
                choiceTypeSelect.parentNode.addEventListener('click', function () { setTimeout(checkChoiceTypeChanged, 100); });
            }

            // 4. MutationObserver (Catches programmatic changes by Select2 widgets)
            if (window.MutationObserver) {
                new MutationObserver(checkChoiceTypeChanged).observe(choiceTypeSelect, {
                    attributes: true, childList: true, subtree: true
                });
            }

            // 5. Polling (The nuclear option to catch anything else)
            setInterval(checkChoiceTypeChanged, 500);
        }
    });
})();
