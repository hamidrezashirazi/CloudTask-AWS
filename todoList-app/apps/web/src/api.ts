import { config } from './config';
import { Todo, TodosResponse, TodoFile, FilesResponse } from "./types";

function getAuthHeader(): string {
    const sessionTokens = JSON.parse(localStorage.getItem('sessionTokens')!);
    return sessionTokens.IdToken.jwtToken;
}

/**
 * Thin wrapper around fetch.
 *
 * Returns the parsed JSON body ONLY when the server answered with a 2xx status.
 * Anything else (404 "Not Found", 403, 500, network/CORS failure) returns null and
 * logs the reason, so callers can no longer mistake an error body such as
 * {"message":"Not Found"} for a successful result.
 */
async function apiFetch<T>(url: string, options: RequestInit = {}): Promise<T | null> {
    try {
        const res = await fetch(url, {
            ...options,
            headers: {
                'Authorization': getAuthHeader(),
                ...options.headers
            }
        });

        if (res.status === 401) {
            window.location.href = './index.html';
            return null;
        }

        if (!res.ok) {
            const detail = await res.text().catch(() => '');
            console.error(`API ${options.method ?? 'GET'} ${url} failed: ${res.status} ${detail}`);
            return null;
        }

        // Some responses may have an empty body; treat that as success with no data.
        const text = await res.text();
        return (text ? JSON.parse(text) : {}) as T;
    } catch (err) {
        console.error('API call failed:', err);
        return null;
    }
}

export async function getTodos(callback: (todos: Todo[]) => void, search = ''): Promise<void> {
    const userID = localStorage.getItem('userID');
    const query = search.trim() ? `?search=${encodeURIComponent(search.trim())}` : '';
    const url = `${config.todoApiEndpoint}${userID}/todos${query}`;

    const data = await apiFetch<TodosResponse>(url);
    if (data) {
        console.log('successfully loaded todos for ', userID);
        // The backend omits the "todos" key entirely when there are no results.
        callback(data.todos ?? []);
    }
}

export async function getTodo(todoID: string, callback: (todo: Todo) => void): Promise<void> {
    const userID = localStorage.getItem('userID');
    const url = `${config.todoApiEndpoint}${userID}/todos/${todoID}`;

    const data = await apiFetch<Todo>(url);
    if (data) {
        console.log('successfully loaded todo:', todoID);
        callback(data);
    }
}

export async function addTodo(dateDue: string, title: string, description: string): Promise<boolean> {
    const userID = localStorage.getItem('userID');
    const url = `${config.todoApiEndpoint}${userID}/todos/add`;

    const options: RequestInit = {
        headers: { 'Content-Type': 'application/json' },
        method: 'POST',
        body: JSON.stringify({ title, description, dateDue }),
    };

    const data = await apiFetch<{ status: string }>(url, options);
    return data?.status === 'success';
}

export async function completeTodo(todoID: string): Promise<boolean> {
    const userID = localStorage.getItem('userID');
    const url = `${config.todoApiEndpoint}${userID}/todos/${todoID}/complete`;

    // The API route is POST /{userID}/todos/{todoID}/complete (a GET returns 404).
    const data = await apiFetch<{ Update: string }>(url, { method: 'POST' });
    return data?.Update === 'Success';
}

export async function deleteTodo(todoID: string): Promise<boolean> {
    const userID = localStorage.getItem('userID');
    const url = `${config.todoApiEndpoint}${userID}/todos/${todoID}/delete`;

    // The API route is DELETE /{userID}/todos/{todoID}/delete (a GET returns 404).
    const data = await apiFetch<{ status: string }>(url, { method: 'DELETE' });
    return data?.status === 'success';
}

export async function addTodoNotes(todoID: string, notes: string): Promise<boolean> {
    const userID = localStorage.getItem('userID');
    const url = `${config.todoApiEndpoint}${userID}/todos/${todoID}/addnotes`;

    const options: RequestInit = {
        headers: { 'Content-Type': 'application/json' },
        method: 'POST',
        body: JSON.stringify({ notes }),
    };

    const data = await apiFetch<{ Update: string }>(url, options);
    return data?.Update === 'Success';
}

export async function getTodoFiles(todoID: string): Promise<TodoFile[]> {
    const url = `${config.filesApiEndpoint}${todoID}/files`;
    const data = await apiFetch<FilesResponse>(url);
    return data?.files ?? [];
}

export async function registerTodoFile(todoID: string, fileName: string, filePath: string): Promise<boolean> {
    const url = `${config.filesApiEndpoint}${todoID}/files/upload`;
    const options: RequestInit = {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ fileName, filePath }),
    };
    const data = await apiFetch<{ status: string }>(url, options);
    return data?.status === 'success';
}

export async function deleteTodoFile(todoID: string, fileID: string, filePath: string): Promise<boolean> {
    const url = `${config.filesApiEndpoint}${todoID}/files/${fileID}/delete`;
    const options: RequestInit = {
        method: 'DELETE',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ filePath }),
    };
    const data = await apiFetch<{ status: string }>(url, options);
    return data?.status === 'success';
}
