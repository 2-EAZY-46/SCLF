const form = document.getElementById("chat-form");
const input = document.getElementById("message-input");
const sendButton = document.getElementById("send-button");
const messagesDiv = document.getElementById("messages");
const quickActions = document.getElementById("quick-actions");

function addMessage(who, text) {
  const row = document.createElement("div");
  row.classList.add("message-row");
  row.classList.add(who === "You" ? "user" : "bot");

  const bubble = document.createElement("div");
  bubble.classList.add("message-bubble");
  bubble.textContent = text;

  row.appendChild(bubble);
  messagesDiv.appendChild(row);
  messagesDiv.scrollTop = messagesDiv.scrollHeight;
}

async function sendToServer(text) {
  setLoading(true);
  try {
    const response = await fetch("/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ message: text }),
    });

    const data = await response.json();
    addMessage("Bot", data.reply);
  } catch (err) {
    console.error("Error talking to server:", err);
    addMessage(
      "Bot",
      "Sorry, something went wrong talking to the server. Please try again."
    );
  } finally {
    setLoading(false);
  }
}

function setLoading(isLoading) {
  input.disabled = isLoading;
  sendButton.disabled = isLoading;
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const text = input.value.trim();
  if (!text) return;

  addMessage("You", text);
  input.value = "";
  input.focus();
  sendToServer(text);
});

// Quick action buttons
if (quickActions) {
  quickActions.addEventListener("click", (event) => {
    const btn = event.target;
    if (!(btn instanceof HTMLButtonElement)) return;

    const action = btn.getAttribute("data-action");
    if (!action) return;

    let text;

    switch (action) {
      case "help":
        text = "help";
        break;
      case "issue":
        // Generic issue text that will trigger the maintenance flow
        text = "Something is broken in my property.";
        break;
      case "rent":
        text = "rent";
        break;
      case "inspection":
        text = "inspection";
        break;
      case "tickets":
        text = "tickets";
        break;
      default:
        return;
    }

    addMessage("You", text);
    sendToServer(text);
  });
}

// Initial welcome message
window.addEventListener("load", () => {
  addMessage(
    "Bot",
    "Hi, I’m your virtual property assistant.\n\nI can:\n- Log maintenance requests\n- Show your rent status\n- Tell you about your next inspection\n\nUse the buttons above or type a message to get started."
  );
});
