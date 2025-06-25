document.addEventListener("DOMContentLoaded", function () {
    const previewBtn = document.getElementById("live-preview-button");

    if (previewBtn) {
        previewBtn.addEventListener("click", function () {
            const contentField = document.querySelector("#id_content");
            const csrfToken = document.querySelector("[name=csrfmiddlewaretoken]")?.value;

            const content = contentField ? contentField.value : "";

            fetch("/admin/email_template/emailtemplate/live-preview/", {
                method: "POST",
                headers: {
                    "Content-Type": "application/x-www-form-urlencoded",
                    "X-CSRFToken": csrfToken,
                },
                body: new URLSearchParams({ content })
            })
            .then(response => response.text())
            .then(html => {
                const win = window.open("", "_blank");
                win.document.open();
                win.document.write(html);
                win.document.close();
            })
            .catch(err => {
                alert("Failed to load preview: " + err);
            });
        });
    }
});
