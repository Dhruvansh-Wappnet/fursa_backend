// Live image preview for Django admin image upload
// Works for file input with id 'id_image' and shows preview below the input

document.addEventListener('DOMContentLoaded', function () {
    var input = document.getElementById('id_image');
    if (input) {
        input.addEventListener('change', function (event) {
            var preview = document.getElementById('image_preview_tag');
            if (!preview) {
                // Create preview image if not exists
                preview = document.createElement('img');
                preview.id = 'image_preview_tag';
                preview.style.maxWidth = '300px';
                preview.style.margin = '10px 0';
                input.parentNode.appendChild(preview);
            }
            var file = event.target.files[0];
            if (file) {
                var reader = new FileReader();
                reader.onload = function (e) {
                    preview.src = e.target.result;
                }
                reader.readAsDataURL(file);
            } else {
                preview.src = '';
            }
        });
    }
});
