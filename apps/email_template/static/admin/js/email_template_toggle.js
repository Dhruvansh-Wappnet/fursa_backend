// Email Template Category Toggle Functionality
(function () {
    'use strict';

    document.addEventListener('DOMContentLoaded', function () {
        // Get all category headers
        const categoryHeaders = document.querySelectorAll('.category-header');

        categoryHeaders.forEach(function (header) {
            // Add click event listener to the entire header
            header.addEventListener('click', function (e) {
                // Prevent default behavior
                e.preventDefault();

                // Toggle the expanded class on the header
                this.classList.toggle('expanded');

                // Get the category templates container
                const templatesContainer = this.nextElementSibling;

                // Toggle the collapsed class
                if (templatesContainer && templatesContainer.classList.contains('category-templates')) {
                    templatesContainer.classList.toggle('collapsed');
                }
            });

            // Make the header keyboard accessible
            header.setAttribute('tabindex', '0');
            header.setAttribute('role', 'button');

            // Add keyboard support (Enter and Space keys)
            header.addEventListener('keydown', function (e) {
                if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    this.click();
                }
            });
        });

        // Optional: Add functionality to expand/collapse all
        // You can add buttons for this if needed
        window.expandAllCategories = function () {
            categoryHeaders.forEach(function (header) {
                header.classList.add('expanded');
                const templatesContainer = header.nextElementSibling;
                if (templatesContainer && templatesContainer.classList.contains('category-templates')) {
                    templatesContainer.classList.remove('collapsed');
                }
            });
        };

        window.collapseAllCategories = function () {
            categoryHeaders.forEach(function (header) {
                header.classList.remove('expanded');
                const templatesContainer = header.nextElementSibling;
                if (templatesContainer && templatesContainer.classList.contains('category-templates')) {
                    templatesContainer.classList.add('collapsed');
                }
            });
        };
    });
})();
