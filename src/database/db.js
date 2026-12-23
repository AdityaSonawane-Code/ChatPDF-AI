
import Dexie from "dexie";

export const db = new Dexie("ChatPDFAI");

db.version(1).stores({
  chats: "++id, title, updatedAt",
  messages: "++id, chatId, createdAt"
});

// Version 2: document text is saved with each chat.
db.version(2).stores({
  chats: "++id, title, updatedAt",
  messages: "++id, chatId, createdAt"
}).upgrade(async (tx) => {
  await tx.table("chats").toCollection().modify((chat) => {
    chat.documentText = chat.documentText || "";
  });
});

export async function saveChat(chat) {
  const data = {
    ...chat,
    updatedAt: Date.now()
  };

  if (chat.id) {
    await db.chats.put(data);
    return chat.id;
  }

  return await db.chats.add(data);
}

export async function getChats() {
  return db.chats.orderBy("updatedAt").reverse().toArray();
}

export async function getChat(id) {
  return db.chats.get(id);
}

export async function deleteChat(id) {
  await db.transaction("rw", db.chats, db.messages, async () => {
    await db.chats.delete(id);
    await db.messages.where("chatId").equals(id).delete();
  });
}

export async function saveMessage(message) {
  return db.messages.add({
    ...message,
    createdAt: Date.now()
  });
}

export async function getMessages(chatId) {
  return db.messages
    .where("chatId")
    .equals(chatId)
    .sortBy("createdAt");
}
