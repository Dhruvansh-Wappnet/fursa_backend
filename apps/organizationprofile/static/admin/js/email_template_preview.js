document.addEventListener("DOMContentLoaded", function () {
  const previewBtn = document.getElementById("live-preview-button");
  const contentField = document.querySelector("#id_content");
  const languageField = document.querySelector("#id_language");

  // -----------------------------
  // Update direction based on language
  // -----------------------------
  function updateContentDirection() {
    if (!languageField) return;

    const language = languageField.value;
    const isRtl = language === "ar";
    const direction = isRtl ? "rtl" : "ltr";
    const textAlign = isRtl ? "right" : "left";

    // 1. Standard textarea (fallback)
    if (contentField) {
      contentField.style.direction = direction;
      contentField.style.textAlign = textAlign;
    }

    // 2. CKEditor
    if (
      window.CKEDITOR &&
      window.CKEDITOR.instances &&
      window.CKEDITOR.instances.id_content
    ) {
      const editor = window.CKEDITOR.instances.id_content;

      if (editor.status === "ready") {
        applyCkEditorDirection(editor, direction, textAlign);
      } else {
        editor.on("instanceReady", function () {
          applyCkEditorDirection(editor, direction, textAlign);
        });
      }
    }
  }

  function applyCkEditorDirection(editor, direction, textAlign) {
    // Editor config
    editor.config.contentsLangDirection = direction;

    if (editor.document && editor.document.getBody()) {
      const body = editor.document.getBody();
      body.setStyle("direction", direction);
      body.setStyle("text-align", textAlign);

      // 🔴 IMPORTANT: set dir attribute
      body.setAttribute("dir", direction);
    }
  }

  // Initial load
  updateContentDirection();

  // On language change
  if (languageField) {
    languageField.addEventListener("change", updateContentDirection);
  }

  // -----------------------------
  // Live Preview
  // -----------------------------
  if (previewBtn) {
    previewBtn.addEventListener("click", function () {
      const csrfToken = document.querySelector(
        "[name=csrfmiddlewaretoken]"
      )?.value;

      let content = "";

      if (
        window.CKEDITOR &&
        window.CKEDITOR.instances &&
        window.CKEDITOR.instances.id_content
      ) {
        content = window.CKEDITOR.instances.id_content.getData();
      } else if (contentField) {
        content = contentField.value;
      }

      const language = languageField ? languageField.value : "en";

      // 🔴 FIX: wrap Arabic content for correct preview
      if (language === "ar") {
        content = `
                    <div dir="rtl" style="direction: rtl; text-align: right;">
                        ${content}
                    </div>
                `;
      }

      fetch("/admin/email_template/emailtemplate/live-preview/", {
        method: "POST",
        headers: {
          "Content-Type": "application/x-www-form-urlencoded",
          "X-CSRFToken": csrfToken,
        },
        body: new URLSearchParams({ content, language }),
      })
        .then((response) => response.text())
        .then((html) => {
          const win = window.open("", "_blank");
          win.document.open();
          win.document.write(html);
          win.document.close();
        })
        .catch((err) => {
          alert("Failed to load preview: " + err);
        });
    });
  }
});
