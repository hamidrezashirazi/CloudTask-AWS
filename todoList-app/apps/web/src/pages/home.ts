import { getTodos, getTodo, addTodo, completeTodo, deleteTodo, addTodoNotes } from '../api';
import { logOut } from '../auth';
import { sendMessage, openChatSession, closeChatSession, restoreChatHistory, clearChatHistory, initChatDropZone, initChatFileInput } from '../chatbot';
import { renderTodos, markCompleted, showAddFilesForm, hideAddFilesForm, addFileName } from '../ui';
import { Todo } from '../types';

document.addEventListener('DOMContentLoaded', () => {

    // Load todos on page load
    getTodos(renderTodos);

    // Restore chat history from previous session
    restoreChatHistory();

    // Auto-connect the chat WebSocket if user is authed. The chat panel renders
    // on page load (input field visible), so a "connect on FAB click" design
    // left users typing into an Offline drawer with no signal that they had to
    // click anything. Connecting eagerly keeps the panel ready.
    if (localStorage.getItem('sessionTokens')) {
        openChatSession();
    }

    // Refresh todos when the bot completes a write so the stats bar reflects
    // bot-initiated changes. The chatbot module emits this event on stream end
    // when the response text suggests data was modified.
    document.addEventListener('chat:writeCompleted', () => {
        getTodos(renderTodos);
    });

    // Sign out button — clear chat history before logging out
    document.getElementById('signOutButton')?.addEventListener('click', () => {
        clearChatHistory();
        logOut();
    });

    // Chatbot — FAB and drawer toggle
    const chatFab = document.getElementById('chatFab') as HTMLElement | null;
    const chatDrawer = document.getElementById('chatDrawer') as HTMLElement | null;
    const chatCloseBtn = document.getElementById('chatCloseBtn') as HTMLElement | null;

    function openDrawer(): void {
        if (!chatDrawer || !chatFab) return;
        chatDrawer.classList.add('open');
        chatFab.style.display = 'none';
        openChatSession();
        initChatDropZone();
        initChatFileInput();
        (document.getElementById('userInput') as HTMLInputElement)?.focus();
    }

    function closeDrawer(): void {
        if (!chatDrawer || !chatFab) return;
        chatDrawer.classList.remove('open');
        chatFab.style.display = 'flex';
        closeChatSession();
    }

    chatFab?.addEventListener('click', openDrawer);
    chatCloseBtn?.addEventListener('click', closeDrawer);

    // Chatbot send on Enter
    document.getElementById('userInput')?.addEventListener('keydown', (e: KeyboardEvent) => {
        if (e.key === 'Enter') {
            e.preventDefault();
            sendMessage();
        }
    });

    // New todo form
    // Each call to addTodo creates a NEW item in DynamoDB (new random todoID), so a
    // double click / double Enter used to create duplicate todos. The flag + disabled
    // button make sure one submit sends exactly one request.
    let addingTodo = false;
    document.getElementById('newTodoForm')?.addEventListener('submit', async (e: Event) => {
        e.preventDefault();
        if (addingTodo) return;
        addingTodo = true;
        const submitBtn = document.getElementById('newTodo-modal-button') as HTMLButtonElement | null;
        if (submitBtn) submitBtn.disabled = true;

        const title = (document.getElementById('newTodoModalTitle') as HTMLInputElement).value.trim();
        const dateDue = (document.getElementById('newTodoModalDateDue') as HTMLInputElement).value;
        const description = (document.getElementById('newTodoModalDescription') as HTMLTextAreaElement).value;

        const ok = await addTodo(dateDue, title, description);
        if (ok) {
            window.location.reload();
        } else {
            alert('Could not add the todo. Please try again.');
            addingTodo = false;
            if (submitBtn) submitBtn.disabled = false;
        }
    });

    // Search todos
    // The page has a search input but no search button, so search on Enter and
    // (debounced) while typing. An empty box shows every todo again.
    const searchInput = document.getElementById('searchTodosFilter') as HTMLInputElement | null;
    const runSearch = () => getTodos(renderTodos, searchInput?.value ?? '');
    let searchTimer: number | undefined;
    searchInput?.addEventListener('input', () => {
        window.clearTimeout(searchTimer);
        searchTimer = window.setTimeout(runSearch, 300);
    });
    searchInput?.addEventListener('keydown', (e: KeyboardEvent) => {
        if (e.key === 'Enter') {
            e.preventDefault();
            window.clearTimeout(searchTimer);
            runSearch();
        }
    });
    document.getElementById('searchTodosButton')?.addEventListener('click', runSearch);

    // Show all todos
    document.getElementById('showAllTodosButton')?.addEventListener('click', () => {
        (document.getElementById('searchTodosFilter') as HTMLInputElement).value = '';
        getTodos(renderTodos);
    });

    // Capture todoID on card Open button click and load todo details immediately
    // (Bootstrap 4 show.bs.modal fires as native event "show", not "show.bs.modal", so we skip that listener)
    document.getElementById('todosList')?.addEventListener('click', (e: MouseEvent) => {
        const btn = (e.target as HTMLElement).closest('[data-todoid]') as HTMLElement | null;
        if (!btn?.dataset?.todoid) return;
        const todoID = btn.dataset.todoid;
        localStorage.setItem('todoID', todoID);
        // Clear the previous todo's details so they don't flash while the new ones load.
        const resetEl = (id: string, text: string) => { const el = document.getElementById(id); if (el) el.textContent = text; };
        resetEl('descriptionTitle', 'Loading…');
        resetEl('descriptionDescription', '');
        resetEl('descriptionDateDue', '');
        resetEl('descriptionDateCreated', '');
        resetEl('filesList', '');
        const notesEl = document.getElementById('descriptionNotes') as HTMLTextAreaElement | null;
        if (notesEl) notesEl.value = '';
        getTodo(todoID, updateModal);
    });

    // Blur focused element before modal hides to avoid aria-hidden focus warning
    document.getElementById('descriptionModal')?.addEventListener('hide.bs.modal', () => {
        (document.activeElement as HTMLElement)?.blur();
    });

    // Hide file form when modal closes
    document.getElementById('descriptionModal')?.addEventListener('hidden.bs.modal', hideAddFilesForm);

    // Save notes
    document.getElementById('saveNotesButton')?.addEventListener('click', () => {
        const todoID = localStorage.getItem('todoID')!;
        const notes = (document.getElementById('descriptionNotes') as HTMLTextAreaElement).value;
        addTodoNotes(todoID, notes).then(ok => {
            if (!ok) alert('Could not save the notes. Please try again.');
        });
    });

    // Mark completed
    document.getElementById('completedButton')?.addEventListener('click', () => {
        const todoID = localStorage.getItem('todoID')!;
        completeTodo(todoID).then(ok => {
            if (!ok) {
                alert('Could not mark the todo as complete. Please try again.');
                return;
            }
            markCompleted();
            getTodos(renderTodos); // refresh the card badge and the stats bar
        });
    });

    // Delete todo
    document.getElementById('deleteTodoButton')?.addEventListener('click', () => {
        const todoID = localStorage.getItem('todoID')!;
        const title = document.getElementById('descriptionTitle')?.textContent ?? '';
        if (confirm(`You are about to delete ~${title}~`)) {
            deleteTodo(todoID).then(ok => {
                if (ok) {
                    window.location.reload();
                } else {
                    alert('Could not delete the todo. Please try again.');
                }
            });
        }
    });

    // Upload attachment via Upload button inside addFilesForm
    document.getElementById('uploadButton')?.addEventListener('click', async () => {
        const todoID = localStorage.getItem('todoID');
        if (!todoID) return;
        const input = document.getElementById('fileinput') as HTMLInputElement;
        const file = input?.files?.[0];
        if (!file) return;

        const uploadBtn = document.getElementById('uploadButton') as HTMLElement;
        if (uploadBtn.dataset.busy === '1') return; // ignore double clicks while an upload runs
        uploadBtn.dataset.busy = '1';

        const { showFileUploading, hideFileUploading, renderFiles, hideAddFilesForm: hideForm } = await import('../ui');
        showFileUploading(file.name);

        try {
            const { uploadToS3 } = await import('../s3upload');
            const { registerTodoFile, getTodoFiles } = await import('../api');

            const key = await uploadToS3(file, todoID);
            // Previously the result of this call was ignored, so if the Files API
            // rejected it the file reached S3 but never appeared in the list.
            const registered = await registerTodoFile(todoID, file.name, key);
            if (!registered) {
                throw new Error('the file was uploaded to S3 but could not be saved to the Files API (check the browser console / CloudWatch logs)');
            }

            hideFileUploading();
            hideForm();
            const fileNameEl = document.getElementById('fileName');
            if (fileNameEl) fileNameEl.textContent = 'Choose File';
            const files = await getTodoFiles(todoID);
            renderFiles(files);
        } catch (err) {
            hideFileUploading();
            console.error('[upload] file upload failed:', err);
            alert(`Upload failed: ${err instanceof Error ? err.message : String(err)}`);
        } finally {
            uploadBtn.dataset.busy = '0';
        }
    });

    // Delete file handler (event delegation on filesList)
    document.getElementById('filesList')?.addEventListener('click', async (e: MouseEvent) => {
        const btn = (e.target as HTMLElement).closest('.delete-file-btn') as HTMLElement | null;
        if (!btn) return;
        const fileID = btn.dataset.fileid!;
        const filePath = btn.dataset.filepath!;
        const todoID = localStorage.getItem('todoID')!;
        if (!confirm('Delete this attachment?')) return;
        const { deleteTodoFile, getTodoFiles } = await import('../api');
        const { renderFiles } = await import('../ui');
        const deleted = await deleteTodoFile(todoID, fileID, filePath);
        if (!deleted) alert('Could not delete the attachment. Please try again.');
        const files = await getTodoFiles(todoID);
        renderFiles(files);
    });

    // Show file upload form
    document.getElementById('showAddFilesButton')?.addEventListener('click', showAddFilesForm);

    // File input change
    document.getElementById('fileinput')?.addEventListener('change', addFileName);

    window.addEventListener('beforeunload', closeChatSession);
});

function updateModal(todo: Todo): void {
    const set = (id: string, value: string) => {
        const el = document.getElementById(id);
        if (el) el.textContent = value;
    };

    set('descriptionTitle', todo.title);
    set('descriptionDescription', todo.description);
    set('descriptionDateDue', todo.dateDue);
    set('descriptionDateCreated', todo.dateCreated);

    const notes = document.getElementById('descriptionNotes') as HTMLTextAreaElement;
    if (notes) notes.value = todo.notes ?? '';

    if (todo.completed) {
        markCompleted();
    } else {
        import('../ui').then(({ markNotCompleted }) => markNotCompleted());
    }

    // Load files for this todo
    import('../api').then(({ getTodoFiles }) => {
        getTodoFiles(todo.todoID).then(files => {
            import('../ui').then(({ renderFiles }) => renderFiles(files));
        });
    });
}
