const resultBox = document.getElementById("result");
const tokenInput = document.getElementById("token");
async function submitToken(token) {
  const body = new URLSearchParams({token});
  const res = await fetch("/attendance/scan", {method:"POST", headers:{"Content-Type":"application/x-www-form-urlencoded"}, body});
  const data = await res.json();
  resultBox.className = res.ok ? "alert alert-success mt-3" : "alert alert-danger mt-3";
  resultBox.textContent = data.message;
}
document.getElementById("scanForm").addEventListener("submit", e => {
  e.preventDefault(); submitToken(tokenInput.value.trim());
});
if (window.Html5Qrcode) {
  const scanner = new Html5Qrcode("reader");
  scanner.start({facingMode:"environment"}, {fps:10, qrbox:220},
    decoded => { tokenInput.value = decoded; scanner.stop(); },
    _ => {}).catch(err => console.warn("Camera unavailable:", err));
}
