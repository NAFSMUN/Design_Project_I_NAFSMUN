document.addEventListener("DOMContentLoaded", () => {
  const cards = document.querySelectorAll(".virtual-rfid-card");
  const dropzone = document.querySelector("#readerDropzone");
  const punchForm = document.querySelector("#punchForm");
  const rfidInput = document.querySelector("#rfid_id");
  const screenText = document.querySelector("#readerScreenText");
  const personText = document.querySelector("#readerPersonText");

  if (!dropzone || !punchForm || !rfidInput) return;

  let draggedCard = null;

  const setReaderMessage = (title, detail, state = "ready") => {
    if (screenText) screenText.textContent = title;
    if (personText) personText.textContent = detail;
    dropzone.dataset.state = state;
  };

  cards.forEach((card) => {
    card.addEventListener("dragstart", (event) => {
      draggedCard = card;
      card.classList.add("is-dragging");
      event.dataTransfer.effectAllowed = "move";
      event.dataTransfer.setData("text/plain", card.dataset.rfid || "");
      setReaderMessage("CARD DETECTED", card.dataset.person || "Move card to reader", "dragging");
    });

    card.addEventListener("dragend", () => {
      card.classList.remove("is-dragging");
      document.querySelectorAll(".virtual-rfid-card").forEach((item) => item.classList.remove("is-dragging"));
      if (!dropzone.classList.contains("drop-hover")) {
        setReaderMessage("READY TO SCAN", "Drag a card here", "ready");
      }
      draggedCard = null;
    });

    // Keyboard/click accessibility: click a card to select it, then click the reader.
    card.addEventListener("click", () => {
      cards.forEach((item) => item.classList.remove("is-selected"));
      card.classList.add("is-selected");
      draggedCard = card;
      setReaderMessage("CARD SELECTED", `${card.dataset.person} — now click the reader`, "dragging");
      dropzone.classList.add("reader-ready");
    });

    card.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        card.click();
      }
    });
  });

  dropzone.addEventListener("dragover", (event) => {
    event.preventDefault();
    event.dataTransfer.dropEffect = "move";
    dropzone.classList.add("drop-hover");
    setReaderMessage("READY TO PUNCH", "Release the card to scan", "dragging");
  });

  dropzone.addEventListener("dragleave", (event) => {
    if (!dropzone.contains(event.relatedTarget)) {
      dropzone.classList.remove("drop-hover");
      setReaderMessage("READY TO SCAN", "Drag a card here", "ready");
    }
  });

  const punchSelectedCard = () => {
    if (!draggedCard) {
      setReaderMessage("NO CARD SELECTED", "Drag or click a card first", "error");
      return;
    }
    const rfid = draggedCard.dataset.rfid;
    if (!rfid) return;
    rfidInput.value = rfid;
    dropzone.classList.remove("drop-hover", "reader-ready");
    dropzone.classList.add("is-scanning");
    setReaderMessage("SCANNING…", draggedCard.dataset.person || rfid, "scanning");
    window.setTimeout(() => punchForm.requestSubmit(), 450);
  };

  dropzone.addEventListener("drop", (event) => {
    event.preventDefault();
    dropzone.classList.remove("drop-hover");
    const droppedRfid = event.dataTransfer.getData("text/plain");
    if (droppedRfid) {
      draggedCard = Array.from(cards).find((card) => card.dataset.rfid === droppedRfid) || draggedCard;
    }
    punchSelectedCard();
  });

  dropzone.addEventListener("click", punchSelectedCard);
  dropzone.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      punchSelectedCard();
    }
  });
});
