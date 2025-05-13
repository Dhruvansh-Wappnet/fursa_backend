(function ($) {
    $(document).ready(function () {
        // Hide the added_by field since it's automatically set
        $('.field-added_by').hide();

        // Add bulk action functionality
        var bulkActionDiv = $('<div class="bulk-actions"></div>');
        var bulkActionSelect = $('<select id="bulk-action-select"></select>');
        var bulkActionButton = $('<button type="button" class="button" id="bulk-action-button">Apply</button>');

        bulkActionSelect.append(
            $('<option value="">---------</option>'),
            $('<option value="add_to_fursa">Add to Fursa Friends</option>'),
            $('<option value="remove_from_fursa">Remove from Fursa Friends</option>')
        );

        bulkActionDiv.append(bulkActionSelect, bulkActionButton);
        $('.actions').append(bulkActionDiv);

        // Handle bulk actions
        $('#bulk-action-button').click(function () {
            var action = $('#bulk-action-select').val();
            var selectedUsers = $('input[name="_selected_action"]:checked').map(function () {
                return $(this).val();
            }).get();

            if (!action || selectedUsers.length === 0) {
                alert('Please select an action and at least one user.');
                return;
            }

            // Send AJAX request to handle bulk action
            $.ajax({
                url: '/admin/fursa_friend/bulk_action/',
                method: 'POST',
                data: {
                    action: action,
                    users: selectedUsers,
                    csrfmiddlewaretoken: $('input[name="csrfmiddlewaretoken"]').val()
                },
                success: function (response) {
                    if (response.success) {
                        window.location.reload();
                    } else {
                        alert('Error: ' + response.message);
                    }
                },
                error: function () {
                    alert('An error occurred while processing the request.');
                }
            });
        });

        // Add select all functionality
        var selectAllCheckbox = $('<input type="checkbox" id="select-all">');
        var selectAllLabel = $('<label for="select-all">Select all</label>');
        $('.actions').prepend(selectAllLabel, selectAllCheckbox);

        $('#select-all').change(function () {
            $('input[name="_selected_action"]').prop('checked', $(this).prop('checked'));
        });

        // Add custom styling
        $('<style>')
            .text(`
                .bulk-actions {
                    margin: 10px 0;
                    padding: 10px;
                    background: #f8f8f8;
                    border: 1px solid #ddd;
                    border-radius: 4px;
                }
                .bulk-actions select {
                    margin-right: 10px;
                }
                .actions-column {
                    text-align: center;
                }
            `)
            .appendTo('head');
    });
})(django.jQuery);
