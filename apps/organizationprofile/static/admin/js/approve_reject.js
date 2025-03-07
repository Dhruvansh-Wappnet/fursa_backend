document.addEventListener("DOMContentLoaded", function () {
    // Function to get a cookie by name
    function getCookie(name) {
        let cookieValue = null;
        if (document.cookie && document.cookie !== "") {
            let cookies = document.cookie.split(";");
            for (let i = 0; i < cookies.length; i++) {
                let cookie = cookies[i].trim();
                if (cookie.substring(0, name.length + 1) === (name + "=")) {
                    cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                    break;
                }
            }
        }
        return cookieValue;
    }

    // Create a modal container and inject it into the body if it doesn't exist.
    let modalContainer = document.createElement("div");
    modalContainer.id = "custom-modal-container";
    modalContainer.style.display = "none";
    modalContainer.style.position = "fixed";
    modalContainer.style.top = "0";
    modalContainer.style.left = "0";
    modalContainer.style.width = "100%";
    modalContainer.style.height = "100%";
    modalContainer.style.background = "rgba(0, 0, 0, 0.5)";
    modalContainer.style.zIndex = "9999";
    modalContainer.style.justifyContent = "center";
    modalContainer.style.alignItems = "center";

    modalContainer.innerHTML = `
        <div id="custom-modal-content" style="background: #fff; padding: 20px; border-radius: 5px; width: 400px; max-width: 90%; box-shadow: 0 2px 8px rgba(0,0,0,0.26);">
            <h3 id="custom-modal-title" style="margin-top: 0;"></h3>
            <div id="custom-modal-body" style="margin: 15px 0;"></div>
            <div id="custom-modal-buttons" style="text-align: right;"></div>
        </div>
    `;
    document.body.appendChild(modalContainer);

    function showModal(title, bodyContent, buttonsHTML) {
        document.getElementById("custom-modal-title").innerHTML = title;
        document.getElementById("custom-modal-body").innerHTML = bodyContent;
        document.getElementById("custom-modal-buttons").innerHTML = buttonsHTML;
        modalContainer.style.display = "flex";
    }

    function hideModal() {
        modalContainer.style.display = "none";
    }

    document.querySelectorAll(".verify").forEach(button => {
        button.addEventListener("click", function () {
            let approveUrl = this.dataset.approveUrl;
            let rejectUrl = this.dataset.rejectUrl;

            // First modal: confirmation to verify the profile
            showModal("Organization Approval", "Do you want to verify the organizer?",
                `<button id="modal-yes" style="margin-right: 10px;">Yes</button>
                 <button id="modal-no">No</button>`
            );

            document.getElementById("modal-yes").addEventListener("click", function () {
                fetch(approveUrl, { method: "GET" })
                    .then(response => response.json())
                    .then(data => {
                        // Remove alert message and simply hide the modal and reload
                        hideModal();
                        location.reload();
                    });
            });

            document.getElementById("modal-no").addEventListener("click", function () {
                hideModal();
                // Show second modal for rejection reason input
                showModal("Reject Reason", "Please provide a reason for rejection:",
                    `<textarea id="modal-rejection-reason" rows="4" style="width: 100%;"></textarea>
                     <div style="margin-top: 10px; text-align: right;">
                         <button id="modal-save" style="margin-right: 10px;">Save</button>
                         <button id="modal-cancel">Cancel</button>
                     </div>`
                );

                document.getElementById("modal-save").addEventListener("click", function () {
                    let reason = document.getElementById("modal-rejection-reason").value;
                    if (reason.trim() !== "") {
                        fetch(rejectUrl, {
                            method: "POST",
                            headers: {
                                "Content-Type": "application/x-www-form-urlencoded",
                                "X-CSRFToken": getCookie("csrftoken")
                            },
                            body: "reason=" + encodeURIComponent(reason)
                        })
                        .then(response => response.json())
                        .then(data => {
                            // Remove alert message and simply hide the modal and reload
                            hideModal();
                            location.reload();
                        });
                    } else {
                        alert("Please provide a rejection reason.");
                    }
                });

                document.getElementById("modal-cancel").addEventListener("click", function () {
                    hideModal();
                });
            });
        });
    });
});
