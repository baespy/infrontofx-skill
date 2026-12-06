window.addEventListener("message", (event) => {
    const message = event.data;
    if (message.action === "refresh") {
        document.getElementById("last-buyer").innerHTML = message.data.lastBuyer;
    }
});
