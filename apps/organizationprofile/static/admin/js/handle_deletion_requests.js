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

    // Create a modal container and inject it into the body if it doesn't exist
    let modalContainer = document.createElement("div");
    modalContainer.id = "deletion-modal-container";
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
        <div id="deletion-modal-content" style="background: #fff; padding: 20px; border-radius: 5px; width: 400px; max-width: 90%; box-shadow: 0 4px 8px rgba(0,0,0,0.2); position: relative;">
            <span id="deletion-modal-close-x" style="position: absolute; top: 10px; right: 15px; font-size: 24px; cursor: pointer; color: #aaa; font-weight: bold;">&times;</span>
            <h3 id="deletion-modal-title" style="margin-top: 0; font-size: 18px; border-bottom: 1px solid #eee; padding-bottom: 10px;"></h3>
            <div id="deletion-modal-body" style="margin: 15px 0; font-size: 14px;"></div>
            <div id="deletion-modal-buttons" style="text-align: right; margin-top: 20px;"></div>
        </div>
    `;
    document.body.appendChild(modalContainer);

    // Close modal when clicking the X button
    document.getElementById("deletion-modal-close-x").addEventListener("click", function () {
        hideModal();
    });

    function showModal(title, bodyContent, buttonsHTML) {
        document.getElementById("deletion-modal-title").innerHTML = title;
        document.getElementById("deletion-modal-body").innerHTML = bodyContent;
        document.getElementById("deletion-modal-buttons").innerHTML = buttonsHTML;
        modalContainer.style.display = "flex";
    }

    function hideModal() {
        modalContainer.style.display = "none";
    }

    document.querySelectorAll(".review-deletion").forEach(button => {
        button.addEventListener("click", function () {
            const approveUrl = this.dataset.approveUrl;
            const rejectUrl = this.dataset.rejectUrl;

            // Show the modal for approval or rejection
            showModal(
                "Deletion Request Review",
                "Do you want to approve or reject this deletion request?",
                `<button id="modal-reject-deletion">Reject</button>
                 <button id="modal-approve-deletion" style="margin-right: 10px;">Approve</button>`
            );

            document.getElementById("modal-approve-deletion").addEventListener("click", function () {
                fetch(approveUrl, {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        "X-CSRFToken": getCookie("csrftoken"),
                    },
                })
                    .then(response => {
                        if (response.ok) {
                            hideModal();
                            location.reload();
                        } else {
                            alert("Failed to approve deletion request.");
                        }
                    })
                    .catch(error => {
                        console.error("Error approving deletion request:", error);
                        hideModal();
                        alert("An error occurred while approving the deletion request.");
                    });
            });

            document.getElementById("modal-reject-deletion").addEventListener("click", function () {
                // Show the modal for rejection reason
                showModal(
                    "Reject Deletion Request",
                    `Please provide a reason for rejecting this deletion request:<br>
                     <textarea id="modal-deletion-rejection-reason" rows="4" style="width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 4px; font-size: 14px; margin-bottom: 10px;"></textarea>
                     <div id="deletion-rejection-error-message" style="color: red; font-size: 0.9em; margin-top: 5px;"></div>`,
                    `<div style="margin-top: 15px; text-align: right;">
                         <button id="modal-deletion-cancel" style="margin-right: 10px;">Cancel</button>
                         <button id="modal-deletion-save" style="margin-right: 10px;">Save</button>
                     </div>`
                );

                document.getElementById("modal-deletion-save").addEventListener("click", function () {
                    const reason = document.getElementById("modal-deletion-rejection-reason").value.trim();
                    const errorMessage = document.getElementById("deletion-rejection-error-message");

                    if (reason === "") {
                        errorMessage.textContent = "Please provide a rejection reason.";
                        return;
                    }

                    errorMessage.textContent = ""; // Clear error message

                    fetch(rejectUrl, {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/x-www-form-urlencoded",
                            "X-CSRFToken": getCookie("csrftoken"),
                        },
                        body: "reason=" + encodeURIComponent(reason),
                    })
                        .then(response => {
                            if (response.ok) {
                                hideModal();
                                location.reload();
                            } else {
                                throw new Error("Failed to reject deletion request.");
                            }
                        })
                        .catch(error => {
                            console.error("Error rejecting deletion request:", error);
                            hideModal();
                            alert("An error occurred while rejecting the deletion request.");
                        });
                });

                document.getElementById("modal-deletion-cancel").addEventListener("click", function () {
                    hideModal();
                });
            });
        });
    });
});
