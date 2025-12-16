const RPC_URL = "/api/jsonrpc";

async function rpc(method, params = {}) {
  const res = await fetch(RPC_URL, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({jsonrpc: "2.0", id: Date.now(), method, params})
  });

  const data = await res.json();
  if (data.error) throw new Error(data.error.message);
  return data.result;
}

function $(id){ return document.getElementById(id); }

/* ----------- LOGIN PAGE ----------- */
async function initAuthLogin(){
    const btn = $("btn_login");
    if (!btn) return;

    btn.onclick = async () => {
        $("login_msg").textContent = "";
        try {
        await rpc("auth.login", {
            login: $("login_login").value,
            password: $("login_password").value
        });
        window.location.href = "/vacations";
        } catch (e) {
        $("login_msg").textContent = e.message;
        }
    };
}

/* ----------- REGISTER PAGE ----------- */
async function initAuthRegister(){
    const btn = $("btn_register");
    if (!btn) return;

    btn.onclick = async () => {
        $("reg_msg").textContent = "";
        try {
        await rpc("auth.register", {
            full_name: $("reg_full_name").value,
            login: $("reg_login").value,
            password: $("reg_password").value
        });
        window.location.href = "/vacations";
        } catch (e) {
        $("reg_msg").textContent = e.message;
        }
    };
    }

/* ----------- VACATIONS PAGE ----------- */
function renderWeeks(model){
    $("who").textContent = model.user_full_name || "";
    $("count").textContent = model.mine_count;

    $("need").textContent = model.mine_need > 0
        ? `Нужно выбрать ещё ${model.mine_need} нед. (всего должно быть 4 недели в году).`
        : "";

    const tbody = $("weeks_body");
    tbody.innerHTML = "";

    for (const w of model.weeks){
        const tr = document.createElement("tr");

    // Подсветка строки "мой отпуск"
    if (w.status === "mine") tr.classList.add("is-mine");

    tr.innerHTML = `
        <td>${w.week}</td>
        <td>${w.start}</td>
        <td>${w.end}</td>
        <td>${
            w.status === "free" ? "Свободно" :
            (w.status === "mine" ? "Мой отпуск" : `Занято: ${w.owner_name}`)
        }</td>
        <td class="actions"></td>
        `;

    const actions = tr.querySelector(".actions");
    const btn = document.createElement("button");

    if (model.readonly){
        btn.textContent = "Только просмотр";
        btn.disabled = true;
        btn.classList.add("btn-readonly");
    } else if (w.status === "free"){
        btn.textContent = "В отпуск";
        btn.classList.add("btn-book");
        btn.onclick = () => toggleWeek(model.year, w.week);
    } else if (w.status === "mine"){
        btn.textContent = "Снять";
            btn.classList.add("btn-remove");
        btn.onclick = () => toggleWeek(model.year, w.week);
    } else {
        btn.textContent = "Занято";
        btn.disabled = true;
        btn.classList.add("btn-busy");
        }

        actions.appendChild(btn);
        tbody.appendChild(tr);
    }
}

async function loadWeeks(year){
    $("status").textContent = "";
    const model = await rpc("weeks.get", {year});
    $("year").value = model.year;
    renderWeeks(model);
}

async function toggleWeek(year, week){
    $("status").textContent = "";
    try{
        await rpc("weeks.toggle", {year, week});
        await loadWeeks(year);
    } catch(e){
        $("status").textContent = e.message;
    }
}

async function initVacations(){
    const btnLoad = $("btn_load");
    if (!btnLoad) return;

    const now = new Date();
    $("year").value = now.getFullYear();

    btnLoad.onclick = async () => {
        try { await loadWeeks(parseInt($("year").value, 10)); }
        catch(e){ $("status").textContent = e.message; }
    };

    $("btn_logout").onclick = async () => {
        try{
        await rpc("auth.logout");
        window.location.href = "/login";
        } catch(e){
        $("status").textContent = e.message;
        }
    };

    $("btn_delete").onclick = async () => {
        if (!confirm("Удалить аккаунт и все ваши отметки отпусков?")) return;
        try{
        await rpc("auth.delete_account");
        window.location.href = "/login";
        } catch(e){
        $("status").textContent = e.message;
        }
    };

    try { await loadWeeks(parseInt($("year").value, 10)); }
    catch(e){ $("status").textContent = e.message; }
}

window.addEventListener("DOMContentLoaded", async () => {
    await initAuthLogin();
    await initAuthRegister();
    await initVacations();
});