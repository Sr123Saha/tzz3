const API_URL = "/api/tasks";

function statusLabel(status) {
    if (status === "new") return "Запрос принят";
    if (status === "processing") return "В обработке";
    if (status === "done") return "Завершён";
    return status;
}

async function loadTasks() {
    const list = document.getElementById("tasks-list");
    list.innerHTML = "Загрузка...";
    try {
        const resp = await fetch(API_URL);
        if (!resp.ok) {
            list.innerHTML = "Ошибка загрузки: " + resp.status;
            return;
        }
        const data = await resp.json();
        list.innerHTML = "";
        data.tasks.forEach(t => {
            const li = document.createElement("li");
            li.className = "task";

            li.innerHTML = `
                <div class="task-main">
                    <span><b>${t.id}.</b> ${t.title}</span>
                    <span class="sub">
                        ${t.description || ""}<br>
                        Статус: <b>${statusLabel(t.status)}</b>,
                        Тип: <b>${t.type === "type1" ? "может подождать" : "важная"}</b>
                    </span>
                </div>
                <div class="task-actions">
                    <button data-id="${t.id}" class="next-status-btn">Следующий статус</button>
                    <button data-id="${t.id}" class="delete-btn">Удалить</button>
                </div>
            `;
            list.appendChild(li);
        });
        if (data.tasks.length === 0) {
            list.innerHTML = "<li>Задач пока нет</li>";
        }
    } catch (e) {
        list.innerHTML = "Ошибка: " + e;
    }
}

async function createTask(title, description, typeVal) {
    const msg = document.getElementById("form-message");
    msg.textContent = "";
    try {
        const resp = await fetch(API_URL, {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({title, description, type: typeVal})
        });
        if (!resp.ok) {
            const err = await resp.json().catch(() => ({}));
            msg.textContent = "Ошибка: " + (err.message || resp.status);
            msg.className = "message error";
            return;
        }
        msg.textContent = "Задача успешно создана";
        msg.className = "message success";
        await loadTasks();
    } catch (e) {
        msg.textContent = "Ошибка: " + e;
        msg.className = "message error";
    }
}

async function nextStatus(id) {
    await fetch(`${API_URL}/${id}/next_status`, {
        method: "PUT"
    });
    await loadTasks();
}

async function deleteTask(id) {
    await fetch(`${API_URL}/${id}`, {method: "DELETE"});
    await loadTasks();
}

document.addEventListener("DOMContentLoaded", () => {
    loadTasks();

    document.getElementById("reload-btn").addEventListener("click", () => {
        loadTasks();
    });

    document.getElementById("task-form").addEventListener("submit", (e) => {
        e.preventDefault();
        const title = document.getElementById("title").value.trim();
        const description = document.getElementById("description").value.trim();
        const typeVal = document.getElementById("type").value;
        if (!title) return;
        createTask(title, description, typeVal);
        document.getElementById("title").value = "";
        document.getElementById("description").value = "";
    });

    document.getElementById("tasks-list").addEventListener("click", (e) => {
        if (e.target.classList.contains("delete-btn")) {
            const id = e.target.getAttribute("data-id");
            deleteTask(id);
        }
        if (e.target.classList.contains("next-status-btn")) {
            const id = e.target.getAttribute("data-id");
            nextStatus(id);
        }
    });
});
