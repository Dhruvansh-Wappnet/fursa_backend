// Robust solution for cycle scope dependent field enabling/disabling
document.addEventListener('DOMContentLoaded', function () {

    // Wait a bit for Django admin forms to fully initialize
    setTimeout(initCycleToggle, 500);

    function initCycleToggle() {
        console.log("Initializing cycle toggle...");

        // Find the cycle_scope select
        var cycleScopeSelect = document.getElementById("id_cycle_scope");
        var cycleYearInput = document.getElementById("id_cycle_year");
        var cycleIndexInput = document.getElementById("id_cycle_index");

        console.log("cycleScopeSelect:", cycleScopeSelect);
        console.log("cycleYearInput:", cycleYearInput);
        console.log("cycleIndexInput:", cycleIndexInput);

        if (!cycleScopeSelect || !cycleYearInput || !cycleIndexInput) {
            console.log("Elements not found, aborting");
            return;
        }

        console.log("All elements found!");

        // Track the last selected value to detect changes
        var lastScopeValue = cycleScopeSelect.value;

        // Function to toggle field states based on scope
        function toggleFields() {
            if (!cycleScopeSelect) return;

            var selectedOption = cycleScopeSelect.options[cycleScopeSelect.selectedIndex];
            if (!selectedOption) return;

            var scopeValue = selectedOption.value;
            console.log("toggleFields called, scope value:", scopeValue);

            if (scopeValue === "custom") {
                console.log("Enabling custom fields");
                cycleYearInput.disabled = false;
                cycleIndexInput.disabled = false;
                cycleYearInput.removeAttribute("readonly");
                cycleIndexInput.removeAttribute("readonly");
            } else {
                console.log("Disabling custom fields");
                cycleYearInput.disabled = true;
                cycleIndexInput.disabled = true;
                // Clear values when disabled
                cycleYearInput.value = "";
                cycleIndexInput.value = "";
            }

            console.log("cycleYearInput.disabled:", cycleYearInput.disabled);
            console.log("cycleIndexInput.disabled:", cycleIndexInput.disabled);

            // Update the last known value
            lastScopeValue = scopeValue;
        }

        // APPROACH 1: Standard change event listener
        cycleScopeSelect.addEventListener('change', function () {
            console.log("Change event fired");
            toggleFields();
        });

        // APPROACH 2: Click monitoring on the select and its parent
        cycleScopeSelect.addEventListener('click', function () {
            setTimeout(checkScopeChanged, 100);
        });

        if (cycleScopeSelect.parentNode) {
            cycleScopeSelect.parentNode.addEventListener('click', function () {
                setTimeout(checkScopeChanged, 100);
            });
        }

        // APPROACH 3: MutationObserver to watch for changes to the select
        if (window.MutationObserver) {
            var observer = new MutationObserver(function (mutations) {
                checkScopeChanged();
            });

            observer.observe(cycleScopeSelect, {
                attributes: true,
                childList: true,
                characterData: true,
                subtree: true
            });
        }

        // APPROACH 4: Polling for changes
        var pollInterval = setInterval(function () {
            checkScopeChanged();
        }, 1000); // Check every second

        // Function to check if scope has changed
        function checkScopeChanged() {
            var currentValue = cycleScopeSelect.value;
            if (currentValue !== lastScopeValue) {
                console.log("Scope changed from", lastScopeValue, "to", currentValue);
                lastScopeValue = currentValue;
                toggleFields();
            }
        }

        // Run the toggle on initial load
        console.log("Running initial toggle");
        toggleFields();

        // Run again after delays to handle any late initializations
        setTimeout(function () {
            console.log("Delayed toggle (500ms)");
            toggleFields();
        }, 500);

        setTimeout(function () {
            console.log("Delayed toggle (2000ms)");
            toggleFields();
        }, 200);

        // Add a global function that can be called from other scripts or the console
        window.refreshCycleToggle = function () {
            console.log("Manual refresh called");
            toggleFields();
        };

        // Add global onclick handlers for all select elements as a last resort
        document.addEventListener('click', function (e) {
            if (e.target && e.target.tagName === 'SELECT') {
                setTimeout(checkScopeChanged, 200);
            }
        });

        console.log("Cycle toggle initialization complete!");
    }
});
