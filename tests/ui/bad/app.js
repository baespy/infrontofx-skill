window.addEventListener("message", () => {
    document.getElementById("menu").hidden = false;
});
window.addEventListener("keydown", () => {
    document.getElementById("menu").classList.add("closed");
});
document.getElementById("buy").addEventListener("click", () => {
    alert("ok");
    throw new Error("planted failure");
});
