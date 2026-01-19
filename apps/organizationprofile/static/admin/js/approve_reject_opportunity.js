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
        <div id="custom-modal-content" style="background: #fff; padding: 20px; border-radius: 5px; width: 400px; max-width: 90%; box-shadow: 0 2px 8px rgba(0,0,0,0.26); position: relative;">
            <span id="modal-close-x" style="position: absolute; top: 10px; right: 15px; font-size: 24px; cursor: pointer; color: #aaa; font-weight: bold;">&times;</span>
            <h3 id="custom-modal-title" style="margin-top: 0;"></h3>
            <div id="custom-modal-body" style="margin: 15px 0;"></div>
            <div id="custom-modal-buttons" style="text-align: right;"></div>
        </div>
    `;
    document.body.appendChild(modalContainer);

    // Close modal when clicking the X button
    document.getElementById("modal-close-x").addEventListener("click", function () {
        hideModal();
    });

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
            const approveUrl = this.dataset.approveUrl;
            const rejectUrl = this.dataset.rejectUrl;

            // Show the modal for approval or rejection
            showModal(
                "Opportunity Approval",
                "Do you want to approve or reject this opportunity?",
                `<button id="modal-reject">Reject</button>
                 <button id="modal-approve" style="margin-right: 10px;">Approve</button>`
            );

            document.getElementById("modal-approve").addEventListener("click", function () {
                fetch(approveUrl, {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        "X-CSRFToken": getCookie("csrftoken"),
                    },
                })
                    .then(response => response.json())
                    .then(data => {
                        hideModal();
                        location.reload(); // Reload the page after approval
                    })
                    .catch(error => {
                        console.error("Error approving opportunity:", error);
                        hideModal();
                        alert("An error occurred while approving the opportunity.");
                    });
            });

            document.getElementById("modal-reject").addEventListener("click", function () {
                // Show the modal for rejection reason
                showModal(
                    "Reject Opportunity",
                    `Please provide a reason for rejection:<br>
                     <textarea id="modal-rejection-reason" rows="4" style="width: 100%;"></textarea>
                     <div id="rejection-error-message" style="color: red; font-size: 0.9em; margin-top: 5px;"></div>`,
                    `<div style="margin-top: 10px; text-align: right;">
                         <button id="modal-cancel" style="margin-right: 10px;">Cancel</button>
                         <button id="modal-save" style="margin-right: 10px;">Save</button>
                     </div>`
                );

                document.getElementById("modal-save").addEventListener("click", function () {
                    const reason = document.getElementById("modal-rejection-reason").value.trim();
                    const errorMessage = document.getElementById("rejection-error-message");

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
                            if (!response.ok) {
                                throw new Error("Failed to reject opportunity.");
                            }
                            return response.json();
                        })
                        .then(data => {
                            hideModal();
                            location.reload(); // Reload the page after rejection
                        })
                        .catch(error => {
                            console.error("Error rejecting opportunity:", error);
                            hideModal();
                            alert("An error occurred while rejecting the opportunity.");
                        });
                });

                document.getElementById("modal-cancel").addEventListener("click", function () {
                    hideModal();
                });
            });
        });
    });
});
