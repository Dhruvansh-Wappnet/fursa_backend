// Pure JavaScript solution for sponsor type dependent filtering
document.addEventListener('DOMContentLoaded', function () {

    // Wait a bit for Django admin forms to fully initialize
    setTimeout(initFilter, 500);

    function initFilter() {

        // Add CSS rule for extreme hiding
        var style = document.createElement('style');
        style.type = 'text/css';
        style.innerHTML = '.truly-hidden { display: none !important; visibility: hidden !important; }';
        document.head.appendChild(style);

        // Helper to log all select elements for debugging
        var allSelects = document.querySelectorAll('select');

        // Save element IDs for reference
        for (var i = 0; i < allSelects.length; i++) {
            var select = allSelects[i];

            // Log options in this select
            for (var j = 0; j < select.options.length; j++) {
                // Option text available if needed
            }
        }

        // Try multiple ways to find sponsor type select
        var sponsorTypeSelect = document.querySelector('select[id*="sponsor_type"]');
        if (!sponsorTypeSelect) {
            sponsorTypeSelect = document.querySelector('select[name*="sponsor_type"]');
        }

        // Try multiple ways to find type of support select
        var supportTypeSelect = document.querySelector('select[id*="type_of_support"]');
        if (!supportTypeSelect) {
            supportTypeSelect = document.querySelector('select[name*="type_of_support"]');
        }

        // If we still don't have the selects, try to find them by scanning options
        if (!sponsorTypeSelect || !supportTypeSelect) {
            for (var i = 0; i < allSelects.length; i++) {
                var select = allSelects[i];
                var options = select.options;

                var hasFinancial = false;
                var hasSupportingPartner = false;
                var hasGold = false;
                var hasTechnical = false;

                for (var j = 0; j < options.length; j++) {
                    var optText = options[j].text.toLowerCase();
                    if (optText.indexOf('financial') !== -1) hasFinancial = true;
                    if (optText.indexOf('supporting partner') !== -1) hasSupportingPartner = true;
                    if (optText.indexOf('gold') !== -1) hasGold = true;
                    if (optText.indexOf('technical') !== -1) hasTechnical = true;
                }

                if (!sponsorTypeSelect && (hasFinancial || hasSupportingPartner)) {
                    sponsorTypeSelect = select;
                } else if (!supportTypeSelect && (hasGold || hasTechnical)) {
                    supportTypeSelect = select;
                }

                if (sponsorTypeSelect && supportTypeSelect) break;
            }
        }

        if (!sponsorTypeSelect || !supportTypeSelect) {
            return;
        }

        // Save the original options for restoration when changing sponsor type
        var originalOptions = [];
        for (var i = 0; i < supportTypeSelect.options.length; i++) {
            originalOptions.push(supportTypeSelect.options[i].cloneNode(true));
        }

        // Track the last selected value to detect changes
        var lastSponsorTypeValue = sponsorTypeSelect.value;

        // Function to get the sponsor type from the selected option
        function getSponsorType() {
            if (!sponsorTypeSelect) return null;

            var selectedOption = sponsorTypeSelect.options[sponsorTypeSelect.selectedIndex];
            if (!selectedOption) return null;

            var text = selectedOption.text.toLowerCase();

            if (text.indexOf('financial') !== -1) return 'financial';
            if (text.indexOf('supporting partner') !== -1) return 'supporting_partner';
            if (text.indexOf('media') !== -1) return 'media';

            return null;
        }

        // Function to filter/rebuild options based on sponsor type
        function filterSupportOptions() {
            if (!supportTypeSelect) return;

            var sponsorType = getSponsorType();

            if (!sponsorType) return;

            // Get the current selected value if any
            var currentValue = supportTypeSelect.value;

            // First restore all original options
            while (supportTypeSelect.options.length > 0) {
                supportTypeSelect.remove(0);
            }

            // Add a clone of each original option back to the select
            for (var i = 0; i < originalOptions.length; i++) {
                var clonedOption = originalOptions[i].cloneNode(true);
                supportTypeSelect.add(clonedOption);
            }

            // Now filter to keep only relevant ones
            var visibleOptions = [];

            // First pass: identify which options to keep
            for (var i = 0; i < supportTypeSelect.options.length; i++) {
                var option = supportTypeSelect.options[i];
                var text = option.text.toLowerCase();
                var value = option.value;

                // Always keep empty option
                if (!value || value === '') {
                    visibleOptions.push(option);
                    continue;
                }

                var shouldKeep = false;

                if (sponsorType === 'financial') {
                    shouldKeep = (
                        text.indexOf('gold') !== -1 ||
                        text.indexOf('silver') !== -1 ||
                        text.indexOf('bronze') !== -1
                    );
                } else if (sponsorType === 'supporting_partner') {
                    // For Supporting Partner: Services, Logistical Support, Incentive Gifts, Equipment and Tools, Other
                    shouldKeep = (
                        text.indexOf('services') !== -1 ||
                        text.indexOf('logistical') !== -1 ||
                        text.indexOf('incentive') !== -1 ||
                        text.indexOf('equipment') !== -1 ||
                        text.indexOf('other') !== -1
                    );
                } else if (sponsorType === 'media') {
                    // Show Media but not Technical Media
                    shouldKeep = (
                        text.indexOf('media') !== -1 &&
                        text.indexOf('technical') === -1
                    );
                }

                if (shouldKeep) {
                    visibleOptions.push(option);
                }
            }

            // Second pass: rebuild the select with only visible options
            // First clear the select again
            while (supportTypeSelect.options.length > 0) {
                supportTypeSelect.remove(0);
            }

            // Add back only the visible options
            for (var i = 0; i < visibleOptions.length; i++) {
                supportTypeSelect.add(visibleOptions[i]);
            }

            // Try to restore the previous value if it still exists and is valid
            var valueStillValid = false;
            for (var i = 0; i < supportTypeSelect.options.length; i++) {
                if (supportTypeSelect.options[i].value === currentValue) {
                    valueStillValid = true;
                    break;
                }
            }

            if (valueStillValid) {
                supportTypeSelect.value = currentValue;
            } else {
                supportTypeSelect.value = '';
            }

            // Update the last known sponsor type value
            lastSponsorTypeValue = sponsorTypeSelect.value;

            // Make sure the select is visible in the page
            supportTypeSelect.style.display = '';
            supportTypeSelect.style.visibility = '';
        }

        // APPROACH 1: Standard change event listener
        sponsorTypeSelect.addEventListener('change', function () {
            filterSupportOptions();
        });

        // APPROACH 2: Click monitoring on the sponsor type select and its parent
        sponsorTypeSelect.addEventListener('click', function () {
            setTimeout(checkSponsorTypeChanged, 100);
        });

        if (sponsorTypeSelect.parentNode) {
            sponsorTypeSelect.parentNode.addEventListener('click', function () {
                setTimeout(checkSponsorTypeChanged, 100);
            });
        }

        // APPROACH 3: MutationObserver to watch for changes to the select
        if (window.MutationObserver) {
            var observer = new MutationObserver(function (mutations) {
                checkSponsorTypeChanged();
            });

            observer.observe(sponsorTypeSelect, {
                attributes: true,
                childList: true,
                characterData: true,
                subtree: true
            });
        }

        // APPROACH 4: Polling for changes
        var pollInterval = setInterval(function () {
            checkSponsorTypeChanged();
        }, 1000); // Check every second

        // Function to check if sponsor type has changed
        function checkSponsorTypeChanged() {
            var currentValue = sponsorTypeSelect.value;
            if (currentValue !== lastSponsorTypeValue) {
                lastSponsorTypeValue = currentValue;
                filterSupportOptions();
            }
        }

        // Run the filter on initial load
        filterSupportOptions();

        // Run again after delays to handle any late initializations
        setTimeout(function () {
            filterSupportOptions();
        }, 500);

        setTimeout(function () {
            filterSupportOptions();
        }, 2000);

        // Add a global function that can be called from other scripts or the console
        window.refreshSponsorTypeFilter = function () {
            filterSupportOptions();
        };

        // Add global onclick handlers for all select elements as a last resort
        document.addEventListener('click', function (e) {
            if (e.target && (e.target.tagName === 'SELECT' || e.target.tagName === 'OPTION')) {
                setTimeout(checkSponsorTypeChanged, 200);
            }
        });
    }
});
