// Switch to false when connecting to the Python backend.
const USE_MOCK = false;

// Fake reply from the project plan (used when USE_MOCK is true).
const MOCK_REPLY = {
  input_type: "message",
  verdict: "high_risk",
  checked_text: "Dear customer, your KYC expires today. bit.ly/xxxx",
  red_flags: [
    {
      id: "urgency",
      match: "expires today",
      reason: "Rushes you so you don't stop to check.",
    },
    {
      id: "shortened_link",
      match: "bit.ly/xxxx",
      reason: "Hides where the link really goes.",
    },
  ],
  next_steps: ["dont_click", "verify_official", "report_1930"],
  qr: null,
};

// Fake reply for QR tab testing when USE_MOCK is true.
function buildMockQrReply(expectingMoney) {
  const isExpecting = expectingMoney === "yes";
  return {
    input_type: "qr",
    verdict: isExpecting ? "high_risk" : "suspicious",
    checked_text: "",
    red_flags: isExpecting
      ? [
          {
            id: "qr_pays_out",
            match: null,
            reason:
              "Scanning a UPI QR code sends money out of your account. You never scan a QR code to receive money.",
          },
        ]
      : [
          {
            id: "qr_pays_out",
            match: null,
            reason: "Check the receiver name and amount carefully before you pay.",
          },
        ],
    next_steps: isExpecting
      ? ["dont_pay", "verify_official", "report_1930"]
      : ["dont_pay", "verify_official"],
    qr: {
      payee_id: "kyc-desk@upi",
      payee_name: "KYC Support Desk",
      amount: 4999,
    },
  };
}

const NEXT_STEP_TEXT = {
  dont_click: "Don't tap the link.",
  dont_pay: "Don't pay or enter your UPI PIN.",
  verify_official: "Check with your bank through its official app or number.",
  report_1930: "If money is already gone, call 1930 or visit cybercrime.gov.in.",
};

const VERDICT_INFO = {
  high_risk: {
    title: "Very likely a scam",
    subtitle: "Do not click links, share codes, or send money.",
  },
  suspicious: {
    title: "Be careful",
    subtitle: "Something looks unusual. Double-check before you act.",
  },
  no_warning_signs: {
    title: "No warning signs found",
    subtitle: "We did not spot common scam signs, but still stay careful.",
  },
};

// DOM elements
const inputScreen = document.getElementById("input-screen");
const resultScreen = document.getElementById("result-screen");
const inputHeading = document.getElementById("input-heading");
const resultHeading = document.getElementById("result-heading");

const tabs = Array.from(document.querySelectorAll('[role="tab"]'));
const panels = {
  message: document.getElementById("panel-message"),
  link: document.getElementById("panel-link"),
  qr: document.getElementById("panel-qr"),
};

const checkForm = document.getElementById("check-form");
const messageInput = document.getElementById("message-input");
const linkInput = document.getElementById("link-input");
const qrFileInput = document.getElementById("qr-file");
const qrFileStatus = document.getElementById("qr-file-status");
const qrPreviewWrap = document.getElementById("qr-preview-wrap");
const qrPreviewImg = document.getElementById("qr-preview-img");

const formError = document.getElementById("form-error");
const formErrorText = document.getElementById("form-error-text");
const loadingBox = document.getElementById("loading-box");
const checkBtn = document.getElementById("check-btn");
const checkAnotherBtn = document.getElementById("check-another-btn");

const verdictBanner = document.getElementById("verdict-banner");
const verdictIcon = document.getElementById("verdict-icon");
const verdictSubtitle = document.getElementById("verdict-subtitle");
const checkedTextSection = document.getElementById("checked-text-section");
const checkedTextBox = document.getElementById("checked-text-box");
const qrDetailsSection = document.getElementById("qr-details-section");
const qrPayeeName = document.getElementById("qr-payee-name");
const qrPayeeId = document.getElementById("qr-payee-id");
const qrAmount = document.getElementById("qr-amount");
const redFlagsList = document.getElementById("red-flags-list");
const noFlagsNote = document.getElementById("no-flags-note");
const nextStepsSection = document.getElementById("next-steps-section");
const nextStepsList = document.getElementById("next-steps-list");

let activeType = "message";
let previewObjectUrl = null;

// -------------------- Tabs (click + keyboard arrows) --------------------
function selectTab(newType, moveFocus = false) {
  activeType = newType;
  clearError();
  const tablist = document.querySelector(".tablist");
  tablist.style.setProperty("--tab-index", String(tabs.findIndex((t) => t.dataset.type === newType)));

  tabs.forEach((tab) => {
    const isSelected = tab.dataset.type === newType;
    tab.setAttribute("aria-selected", String(isSelected));
    tab.tabIndex = isSelected ? 0 : -1;
    if (isSelected && moveFocus) {
      tab.focus();
    }
  });

  Object.entries(panels).forEach(([type, panel]) => {
    panel.hidden = type !== newType;
  });
}

tabs.forEach((tab, index) => {
  tab.addEventListener("click", () => {
    selectTab(tab.dataset.type);
  });

  tab.addEventListener("keydown", (event) => {
    let nextIndex = null;
    if (event.key === "ArrowRight") {
      nextIndex = (index + 1) % tabs.length;
    } else if (event.key === "ArrowLeft") {
      nextIndex = (index - 1 + tabs.length) % tabs.length;
    } else if (event.key === "Home") {
      nextIndex = 0;
    } else if (event.key === "End") {
      nextIndex = tabs.length - 1;
    }

    if (nextIndex !== null) {
      event.preventDefault();
      selectTab(tabs[nextIndex].dataset.type, true);
    }
  });
});

// -------------------- QR photo selection & preview --------------------
qrFileInput.addEventListener("change", () => {
  clearError();
  clearQrPreview();

  const file = qrFileInput.files && qrFileInput.files[0];
  if (!file) {
    qrFileStatus.textContent = "No photo chosen yet";
    return;
  }

  qrFileStatus.textContent = `Selected: ${file.name}`;
  previewObjectUrl = URL.createObjectURL(file);
  qrPreviewImg.src = previewObjectUrl;
  qrPreviewWrap.hidden = false;
});

function clearQrPreview() {
  if (previewObjectUrl) {
    URL.revokeObjectURL(previewObjectUrl);
    previewObjectUrl = null;
  }
  qrPreviewImg.removeAttribute("src");
  qrPreviewWrap.hidden = true;
}

// -------------------- Error & Loading helpers --------------------
function showError(message, focusTarget) {
  formErrorText.textContent = message;
  formError.hidden = false;
  if (focusTarget) {
    focusTarget.focus();
  }
}

function clearError() {
  formError.hidden = true;
  formErrorText.textContent = "";
}

function setLoading(isLoading) {
  loadingBox.hidden = !isLoading;
  checkBtn.disabled = isLoading;
  checkBtn.setAttribute("aria-busy", String(isLoading));
  checkBtn.textContent = isLoading ? "Checking..." : "Check now";
}

// -------------------- Form submission --------------------
checkForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearError();

  const validation = validateInput();
  if (!validation.valid) {
    showError(validation.error, validation.focusTarget);
    return;
  }

  setLoading(true);
  try {
    const result = USE_MOCK
      ? await runMockCheck(validation.payload)
      : await runBackendCheck(validation.payload);
    renderResult(result);
    showScreen("result");
  } catch (err) {
    showError(err.message || "Something went wrong. Please try again.");
  } finally {
    setLoading(false);
  }
});

function validateInput() {
  if (activeType === "message") {
    const content = messageInput.value.trim();
    if (!content) {
      return {
        valid: false,
        error: "Please paste a message first.",
        focusTarget: messageInput,
      };
    }
    return { valid: true, payload: { type: "message", content } };
  }

  if (activeType === "link") {
    const content = linkInput.value.trim();
    if (!content) {
      return {
        valid: false,
        error: "Please paste a link first.",
        focusTarget: linkInput,
      };
    }
    return { valid: true, payload: { type: "link", content } };
  }

  const file = qrFileInput.files && qrFileInput.files[0];
  if (!file) {
    return {
      valid: false,
      error: "Please choose a QR code photo first.",
      focusTarget: qrFileInput,
    };
  }

  const selectedRadio = checkForm.querySelector('input[name="expecting_money"]:checked');
  if (!selectedRadio) {
    return {
      valid: false,
      error: "Please choose Yes or No for the money question.",
      focusTarget: document.getElementById("expecting-yes"),
    };
  }

  return {
    valid: true,
    payload: {
      type: "qr",
      file,
      expecting_money: selectedRadio.value,
    },
  };
}

function runMockCheck(payload) {
  return new Promise((resolve) => {
    setTimeout(() => {
      if (payload.type === "qr") {
        resolve(buildMockQrReply(payload.expecting_money));
        return;
      }
      resolve(MOCK_REPLY);
    }, 450);
  });
}

async function runBackendCheck(payload) {
  let response;

  try {
    if (payload.type === "qr") {
      const formData = new FormData();
      formData.append("image", payload.file);
      formData.append("expecting_money", payload.expecting_money);
      response = await fetch("/api/check-qr", {
        method: "POST",
        body: formData,
      });
    } else {
      response = await fetch("/api/check", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          type: payload.type,
          content: payload.content,
        }),
      });
    }
  } catch {
    throw new Error("Could not connect right now. Please check your internet and try again.");
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const serverMessage = data && typeof data.error === "string" ? data.error : "";
    throw new Error(serverMessage || "Could not check this right now. Please try again.");
  }

  return data;
}

// -------------------- Render Result Screen --------------------
function renderResult(data) {
  const verdictKey = VERDICT_INFO[data.verdict] ? data.verdict : "suspicious";
  const verdictCopy = VERDICT_INFO[verdictKey];

  verdictBanner.className = `verdict-banner verdict-${verdictKey}`;
  verdictIcon.replaceChildren(createVerdictIcon(verdictKey));
  resultHeading.textContent = verdictCopy.title;
  verdictSubtitle.textContent = verdictCopy.subtitle;

  const flags = Array.isArray(data.red_flags) ? data.red_flags : [];

  // Checked text with safe textContent highlighting
  if (typeof data.checked_text === "string" && data.checked_text.length > 0) {
    renderHighlightedText(checkedTextBox, data.checked_text, flags);
    checkedTextSection.hidden = false;
  } else {
    checkedTextBox.textContent = "";
    checkedTextSection.hidden = true;
  }

  // QR details (only when qr is present)
  if (data.qr && typeof data.qr === "object") {
    qrPayeeName.textContent = data.qr.payee_name || "Not shown";
    qrPayeeId.textContent = data.qr.payee_id || "Not shown";
    qrAmount.textContent = formatQrAmount(data.qr.amount);
    qrDetailsSection.hidden = false;
  } else {
    qrDetailsSection.hidden = true;
  }

  // Red flags list
  redFlagsList.textContent = "";
  const flagsCount = document.getElementById("flags-count");
  flagsCount.textContent = String(flags.length);
  flagsCount.hidden = flags.length === 0;
  document.querySelector(".hover-hint").hidden = !flags.some(
    (f) => typeof f.match === "string" && f.match.length > 0 && String(data.checked_text || "").includes(f.match)
  );
  if (flags.length > 0) {
    noFlagsNote.hidden = true;
    flags.forEach((flag, index) => {
      const item = document.createElement("li");
      item.className = verdictKey === "high_risk" ? "flag-item flag-item-high" : "flag-item";
      item.dataset.flag = String(index);
      item.style.setProperty("--i", String(index));
      item.tabIndex = 0;
      linkFlagHover(item, index);

      if (typeof flag.match === "string" && flag.match.length > 0) {
        const matchTag = document.createElement("span");
        matchTag.className = "flag-match";
        matchTag.textContent = `"${flag.match}"`;
        item.appendChild(matchTag);
      }

      const reason = document.createElement("p");
      reason.className = "flag-reason";
      reason.textContent = flag.reason || "";
      item.appendChild(reason);

      redFlagsList.appendChild(item);
    });
  } else {
    noFlagsNote.hidden = false;
  }

  // Next steps list
  nextStepsList.textContent = "";
  const steps = Array.isArray(data.next_steps) ? data.next_steps : [];
  const validSteps = steps.filter((stepId) => NEXT_STEP_TEXT[stepId]);

  if (validSteps.length > 0) {
    validSteps.forEach((stepId, index) => {
      const li = document.createElement("li");
      li.style.setProperty("--i", String(index));
      li.textContent = NEXT_STEP_TEXT[stepId];
      nextStepsList.appendChild(li);
    });
    nextStepsSection.hidden = false;
  } else {
    nextStepsSection.hidden = true;
  }
}

function formatQrAmount(amount) {
  if (amount === null || amount === undefined || amount === "") {
    return "Not set (you would type the amount)";
  }
  return `Rs. ${amount}`;
}

// Highlights every match inside checked_text using textContent and <mark>, never innerHTML.
function renderHighlightedText(container, text, redFlags) {
  container.textContent = "";

  const ranges = [];
  redFlags.forEach((flag, flagIndex) => {
    if (!flag || typeof flag.match !== "string" || flag.match.length === 0) {
      return;
    }
    let searchFrom = 0;
    while (searchFrom < text.length) {
      const index = text.indexOf(flag.match, searchFrom);
      if (index === -1) {
        break;
      }
      ranges.push({ start: index, end: index + flag.match.length, flagIndex });
      searchFrom = index + flag.match.length;
    }
  });

  ranges.sort((a, b) => a.start - b.start || b.end - a.end);

  // Merge or drop overlapping ranges so every character renders once.
  const nonOverlapping = [];
  let lastEnd = 0;
  ranges.forEach((range) => {
    if (range.start >= lastEnd) {
      nonOverlapping.push(range);
      lastEnd = range.end;
    }
  });

  let cursor = 0;
  nonOverlapping.forEach(({ start, end, flagIndex }) => {
    if (start > cursor) {
      container.appendChild(document.createTextNode(text.slice(cursor, start)));
    }
    const mark = document.createElement("mark");
    mark.className = "flag-highlight";
    mark.dataset.flag = String(flagIndex);
    linkFlagHover(mark, flagIndex);
    mark.textContent = text.slice(start, end);
    container.appendChild(mark);
    cursor = end;
  });

  if (cursor < text.length) {
    container.appendChild(document.createTextNode(text.slice(cursor)));
  }
}

function createVerdictIcon(verdict) {
  const svgNs = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(svgNs, "svg");
  svg.setAttribute("width", "36");
  svg.setAttribute("height", "36");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("fill", "none");
  svg.setAttribute("aria-hidden", "true");

  if (verdict === "high_risk") {
    const octagon = document.createElementNS(svgNs, "path");
    octagon.setAttribute(
      "d",
      "M7.86 2H16.14L22 7.86V16.14L16.14 22H7.86L2 16.14V7.86L7.86 2Z"
    );
    octagon.setAttribute("stroke", "currentColor");
    octagon.setAttribute("stroke-width", "2.2");
    octagon.setAttribute("stroke-linejoin", "round");

    const line = document.createElementNS(svgNs, "path");
    line.setAttribute("d", "M12 7.5V13");
    line.setAttribute("stroke", "currentColor");
    line.setAttribute("stroke-width", "2.4");
    line.setAttribute("stroke-linecap", "round");

    const dot = document.createElementNS(svgNs, "circle");
    dot.setAttribute("cx", "12");
    dot.setAttribute("cy", "16.5");
    dot.setAttribute("r", "1.3");
    dot.setAttribute("fill", "currentColor");

    svg.append(octagon, line, dot);
    return svg;
  }

  if (verdict === "suspicious") {
    const triangle = document.createElementNS(svgNs, "path");
    triangle.setAttribute(
      "d",
      "M12 3L21.5 19.5C21.8 20.05 21.4 20.75 20.75 20.75H3.25C2.6 20.75 2.2 20.05 2.5 19.5L12 3Z"
    );
    triangle.setAttribute("stroke", "currentColor");
    triangle.setAttribute("stroke-width", "2.2");
    triangle.setAttribute("stroke-linejoin", "round");

    const line = document.createElementNS(svgNs, "path");
    line.setAttribute("d", "M12 9.5V14");
    line.setAttribute("stroke", "currentColor");
    line.setAttribute("stroke-width", "2.4");
    line.setAttribute("stroke-linecap", "round");

    const dot = document.createElementNS(svgNs, "circle");
    dot.setAttribute("cx", "12");
    dot.setAttribute("cy", "17.2");
    dot.setAttribute("r", "1.2");
    dot.setAttribute("fill", "currentColor");

    svg.append(triangle, line, dot);
    return svg;
  }

  // no_warning_signs: neutral info circle (never a green checkmark or "safe")
  const circle = document.createElementNS(svgNs, "circle");
  circle.setAttribute("cx", "12");
  circle.setAttribute("cy", "12");
  circle.setAttribute("r", "9.5");
  circle.setAttribute("stroke", "currentColor");
  circle.setAttribute("stroke-width", "2.2");

  const stem = document.createElementNS(svgNs, "path");
  stem.setAttribute("d", "M12 11V16.5");
  stem.setAttribute("stroke", "currentColor");
  stem.setAttribute("stroke-width", "2.4");
  stem.setAttribute("stroke-linecap", "round");

  const dot = document.createElementNS(svgNs, "circle");
  dot.setAttribute("cx", "12");
  dot.setAttribute("cy", "7.8");
  dot.setAttribute("r", "1.25");
  dot.setAttribute("fill", "currentColor");

  svg.append(circle, stem, dot);
  return svg;
}

// -------------------- Screen switching --------------------
function showScreen(screenName) {
  const isResult = screenName === "result";
  inputScreen.hidden = isResult;
  resultScreen.hidden = !isResult;
  const shown = isResult ? resultScreen : inputScreen;
  shown.classList.remove("card-enter");
  void shown.offsetWidth; // restart the CSS animation
  shown.classList.add("card-enter");

  window.scrollTo({ top: 0, behavior: "smooth" });
  if (isResult) {
    resultHeading.focus();
  } else {
    inputHeading.focus();
  }
}

checkAnotherBtn.addEventListener("click", () => {
  checkForm.reset();
  clearError();
  clearQrPreview();
  qrFileStatus.textContent = "No photo chosen yet";
  showScreen("input");
});


// ==================== Interactions added with the theme rework ====================

// Hovering, focusing or tapping a warning sign lights up its words in the text, and back.
function setFlagActive(flagIndex, isActive) {
  document
    .querySelectorAll(`[data-flag="${flagIndex}"]`)
    .forEach((el) => el.classList.toggle("is-active", isActive));
}

function linkFlagHover(el, flagIndex) {
  el.addEventListener("mouseenter", () => setFlagActive(flagIndex, true));
  el.addEventListener("mouseleave", () => setFlagActive(flagIndex, false));
  el.addEventListener("focus", () => setFlagActive(flagIndex, true));
  el.addEventListener("blur", () => setFlagActive(flagIndex, false));
  el.addEventListener("click", () => {
    const mark = checkedTextBox.querySelector(`mark[data-flag="${flagIndex}"]`);
    if (mark && el.tagName === "LI") {
      mark.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  });
}

// ---- Themes: Sage, Ocean, Dusk (saved on this device only) ----
const THEMES = ["sage", "ocean", "dusk"];
const themeButtons = Array.from(document.querySelectorAll("[data-theme-choice]"));

function applyTheme(name, save) {
  if (!THEMES.includes(name)) return;
  document.documentElement.setAttribute("data-theme", name);
  themeButtons.forEach((btn) => {
    const on = btn.dataset.themeChoice === name;
    btn.setAttribute("aria-checked", String(on));
    btn.tabIndex = on ? 0 : -1;
  });
  if (save) {
    try {
      localStorage.setItem("traplens-theme", name);
    } catch {
      /* private mode: theme just isn't remembered */
    }
  }
}

themeButtons.forEach((btn, index) => {
  btn.addEventListener("click", () => applyTheme(btn.dataset.themeChoice, true));
  btn.addEventListener("keydown", (event) => {
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key];
    if (!step) return;
    event.preventDefault();
    const next = themeButtons[(index + step + themeButtons.length) % themeButtons.length];
    applyTheme(next.dataset.themeChoice, true);
    next.focus();
  });
});
applyTheme(document.documentElement.getAttribute("data-theme") || "sage", false);

// ---- Character counter ----
const messageCount = document.getElementById("message-count");
function updateCount() {
  const n = messageInput.value.length;
  messageCount.textContent = `${n} / 5000`;
  messageCount.classList.toggle("is-near-limit", n > 4500);
}
messageInput.addEventListener("input", updateCount);

// ---- Example chips, Paste and Clear ----
function fillInput(input, text) {
  input.value = text;
  input.dispatchEvent(new Event("input", { bubbles: true }));
  clearError();
  input.focus();
}

document.querySelectorAll("[data-fill]").forEach((chip) => {
  chip.addEventListener("click", () => {
    fillInput(document.getElementById(chip.dataset.fill), chip.dataset.example);
  });
});

document.querySelectorAll("[data-clear]").forEach((btn) => {
  btn.addEventListener("click", () => fillInput(document.getElementById(btn.dataset.clear), ""));
});

document.querySelectorAll("[data-paste-into]").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const input = document.getElementById(btn.dataset.pasteInto);
    try {
      const text = await navigator.clipboard.readText();
      if (text) fillInput(input, text);
    } catch {
      input.focus();
      showError("Your browser blocked pasting. Press Ctrl + V (or long-press and Paste) instead.");
    }
  });
});

// ---- Ctrl/Cmd + Enter submits ----
[messageInput, linkInput].forEach((input) => {
  input.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
      event.preventDefault();
      checkForm.requestSubmit();
    }
  });
});

// ---- Drag and drop a QR photo ----
const qrDrop = document.getElementById("qr-drop");
["dragenter", "dragover"].forEach((type) =>
  qrDrop.addEventListener(type, (event) => {
    event.preventDefault();
    qrDrop.classList.add("is-dragover");
  })
);
["dragleave", "drop"].forEach((type) =>
  qrDrop.addEventListener(type, () => qrDrop.classList.remove("is-dragover"))
);
qrDrop.addEventListener("drop", (event) => {
  event.preventDefault();
  const file = event.dataTransfer && event.dataTransfer.files[0];
  if (!file) return;
  if (!/^image\/(png|jpeg)$/.test(file.type)) {
    showError("Please drop a PNG or JPEG photo of the QR code.");
    return;
  }
  const dt = new DataTransfer();
  dt.items.add(file);
  qrFileInput.files = dt.files;
  qrFileInput.dispatchEvent(new Event("change", { bubbles: true }));
});

// Reset the counter when starting over.
checkAnotherBtn.addEventListener("click", updateCount);
