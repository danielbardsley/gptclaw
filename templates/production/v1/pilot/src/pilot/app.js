"use strict";
const byId = id => document.getElementById(id);
const login = byId("login");
const logout = byId("logout");
const submit = byId("submit");
const message = byId("message");
const saved = byId("saved");
const path = location.pathname;
const api = "/api/v1";
const key = crypto.randomUUID();

async function call(url, method, body) {
  const reply = await fetch(api + url, {
    method,
    headers: body && {"Content-Type": "application/json"},
    body: body && JSON.stringify(body),
    redirect: "error",
    credentials: "same-origin",
  });
  if (reply.status === 401) signedOut();
  if (!reply.ok) throw new Error("Request unavailable");
  if (reply.status !== 204) return reply.json();
}

function signedOut() {
  login.hidden = false;
  logout.hidden = submit.hidden = saved.hidden = true;
  byId("record").textContent = "";
  byId("token").value = "";
  byId("account").focus();
}

function show(result) {
  submit.hidden = true;
  saved.hidden = false;
  byId("record").textContent = result.subject;
  const labels = {
    captured: "Receipt saved in the development inbox.",
    accepted: "Receipt submitted for delivery.",
    off: "Sending is disabled.",
    suppressed: "Delivery is suppressed.",
  };
  message.textContent = labels[result.state] || "Delivery needs review. Do not resubmit.";
}

login.onsubmit = async event => {
  event.preventDefault();
  const account = byId("account").value;
  const token = byId("token").value;
  byId("token").value = "";
  try {
    await call("/session", "POST", {account, token});
    message.textContent = "";
    login.hidden = true;
    logout.hidden = false;
    if (path !== "/") {
      show(await call(path, "GET"));
    } else {
      submit.hidden = false;
      byId("subject").focus();
    }
  } catch {
    message.textContent = "Check your sign-in and access to this request.";
  }
};

submit.onsubmit = async event => {
  event.preventDefault();
  const subject = byId("subject").value.trim();
  if (!subject) {
    message.textContent = "Enter a request.";
    return;
  }
  const button = submit.querySelector("button");
  button.disabled = true;
  try {
    const record = await call("/requests", "POST", {id: key, subject});
    history.replaceState(null, "", "/requests/" + key);
    show(record);
  } catch {
    message.textContent = "Check your connection and retry this request unchanged.";
  } finally {
    button.disabled = false;
  }
};

logout.onclick = async () => {
  try {
    await call("/session", "DELETE");
    location.reload();
  } catch {
    message.textContent = "Could not confirm sign-out. Retry.";
  }
};
