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
        <div id="deletion-modal-content" style="background: #fff; padding: 20px; border-radius: 5px; width: 400px; max-width: 90%; box-shadow: 0 4px 8px rgba(0,0,0,0.2);">
            <h3 id="deletion-modal-title" style="margin-top: 0; color: #333; font-size: 18px; border-bottom: 1px solid #eee; padding-bottom: 10px;"></h3>
            <div id="deletion-modal-body" style="margin: 15px 0; font-size: 14px; color: #444;"></div>
            <div id="deletion-modal-buttons" style="text-align: right; margin-top: 20px;"></div>
        </div>
    `;
    document.body.appendChild(modalContainer);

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
                `<button id="modal-reject-deletion" style="background-color: #ba2121; color: #fff; border: none; border-radius: 4px; padding: 8px 15px; font-size: 13px; font-weight: bold; cursor: pointer; margin-left: 10px;">Reject</button>
                 <button id="modal-approve-deletion" style="background-color: #417690; color: #fff; border: none; border-radius: 4px; padding: 8px 15px; font-size: 13px; font-weight: bold; cursor: pointer;">Approve</button>`
            );

            document.getElementById("modal-approve-deletion").addEventListener("click", function () {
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
                        console.error("Error approving deletion request:", error);
                        hideModal();
                        alert("An error occurred while approving the deletion request.");
                    });
            });

            document.getElementById("modal-reject-deletion").addEventListener("click", function () {
                hideModal();

                // Show the modal for rejection reason
                showModal(
                    "Reject Deletion Request",
                    "Please provide a reason for rejecting this deletion request:",
                    `<textarea id="modal-deletion-rejection-reason" rows="4" style="width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 4px; font-size: 14px; margin-bottom: 10px;"></textarea>
                     <div style="margin-top: 15px; text-align: right;">
                         <button id="modal-deletion-cancel" style="background-color: #f8f8f8; color: #333; border: 1px solid #ddd; border-radius: 4px; padding: 8px 15px; font-size: 13px; font-weight: bold; cursor: pointer; margin-left: 10px;">Cancel</button>
                         <button id="modal-deletion-save" style="background-color: #417690; color: #fff; border: none; border-radius: 4px; padding: 8px 15px; font-size: 13px; font-weight: bold; cursor: pointer;">Save</button>
                     </div>`
                );

                document.getElementById("modal-deletion-save").addEventListener("click", function () {
                    const reason = document.getElementById("modal-deletion-rejection-reason").value.trim();
                    if (reason === "") {
                        alert("Rejection reason is required.");
                        return;
                    }
                    fetch(rejectUrl, {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/x-www-form-urlencoded", // Use form-urlencoded
                            "X-CSRFToken": getCookie("csrftoken"),
                        },
                        body: "reason=" + encodeURIComponent(reason), // Pass rejection reason as form data
                    })
                        .then(response => {
                            if (!response.ok) {
                                throw new Error("Failed to reject deletion request.");
                            }
                            return response.json();
                        })
                        .then(data => {
                            hideModal();
                            location.reload(); // Reload the page after rejection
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
