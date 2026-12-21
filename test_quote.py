import io
import unittest
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock, patch

from PIL import Image
from pyrogram.types import Message, TextQuote
from handlers import quote


class QuoteTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.client = AsyncMock()
        app = Mock()
        app.on_message.return_value = lambda fn: setattr(self, "command", fn)
        with patch.dict("sys.modules", {"stick": Mock()}):
            quote.register(app, None)
        self.source = NS(forward_origin=None, from_user=None, sender_chat=None,
                         text=None, caption=None, sticker=None, photo=NS(file_size=100),
                         reply_sticker=AsyncMock())
        self.cmd = Message(id=2, text="/q", reply_to_message=self.source)

    async def test_selected_caption(self):
        self.source.caption = "before selected words after"
        self.cmd.quote = TextQuote(text="selected words", position=7)
        with patch.object(quote, "_quote_sticker", wraps=quote._quote_sticker) as draw:
            await self.command(self.client, self.cmd)
            self.assertEqual(draw.call_args.args[1], "selected words")
        self.client.download_media.assert_not_awaited()

    async def test_selected_line_and_normal_reply(self):
        self.source.photo = None
        self.source.text = "first\nsecond line\nlast"
        with patch.object(quote, "_quote_sticker", wraps=quote._quote_sticker) as draw:
            await self.command(self.client, self.cmd)
            self.assertEqual(draw.call_args.args[1], self.source.text)
            self.cmd.quote = TextQuote(text="second line", position=6)
            await self.command(self.client, self.cmd)
            self.assertEqual(draw.call_args.args[1], "second line")

    async def test_photo(self):
        for size in [(600,300),(300,700),(512,512)]:
            stream = io.BytesIO()
            Image.new("RGB",size,"red").save(stream,"JPEG")
            self.client.download_media.return_value = stream
            await self.command(self.client,self.cmd)
            buf = self.source.reply_sticker.await_args.kwargs["sticker"]
            self.assertLess(len(buf.getvalue()),512*1024)
            with Image.open(buf) as card:
                self.assertEqual(max(card.size),512)
                self.assertLessEqual(card.height,512)
                self.assertGreater(card.getpixel((card.width//2,card.height//2))[0],220)

    async def test_parent_selection(self):
        self.cmd.text="/q r"
        self.source.photo=None
        self.source.text="reply"
        self.source.quote=NS(text="one")
        with patch.object(quote,"_resolve_parent_reply",AsyncMock(return_value=self.source)), patch.object(quote,"_quote_sticker") as draw:
            await self.command(self.client,self.cmd)
            self.assertEqual(draw.call_args.args[-1],"one")

    async def test_sticker_image(self):
        self.source.photo = None
        self.source.sticker = NS(is_animated=False, is_video=False, emoji=None)
        stream = io.BytesIO()
        Image.new("RGBA",(160,120),"red").save(stream,"WEBP")
        self.client.download_media.return_value = stream
        await self.command(self.client, self.cmd)
        with Image.open(self.source.reply_sticker.await_args.kwargs["sticker"]) as card:
            self.assertGreater(card.getpixel((card.width//2,card.height//2))[0],220)

    async def test_count_order(self):
        self.source.id = 10
        self.source.chat = self.cmd.chat = NS(id=-42)
        self.source.photo = None
        self.source.text = "hello"
        self.cmd.id = 15
        self.client.get_messages.return_value = [
            Message(id=14,text="etc"), Message(id=13,text="hi"),
            Message(id=12,empty=True), Message(id=11,text="other",message_thread_id=8)]
        for n in (2,3):
            self.cmd.text = f"/q {n}"
            with patch.object(quote, "_conversation", wraps=quote._conversation) as render:
                await self.command(self.client, self.cmd)
                rows = render.call_args.args[0]
                self.assertEqual([r[1] for r in rows],["hello","hi","etc"][:n])
            sent = self.source.reply_sticker.await_args.kwargs["sticker"]
            with Image.open(sent) as card:
                self.assertEqual(max(card.size),512)
                self.assertLessEqual(card.height,512)
            self.client.get_messages.assert_awaited_with(-42,[11,12,13,14],replies=0)
        self.assertEqual(self.source.reply_sticker.await_count,2)

    async def test_exact_parent_and_selected_fragment(self):
        parent = Message(id=8, text="first second", from_user=NS(first_name="Cherry"))
        msg = Message(id=12, text="reply", reply_to_message_id=8)
        known = {8: parent, 11: Message(id=11,text="unrelated")}
        self.assertEqual(await quote._reply_info(self.client,msg,known),("Cherry","first second"))
        msg.quote = TextQuote(text="second",position=6)
        self.assertEqual(await quote._reply_info(self.client,msg,known),("Cherry","second"))
        self.client.get_messages.assert_not_awaited()
        self.assertIsNone(await quote._reply_info(self.client,parent,known))

    async def test_missing_parent(self):
        msg = Message(id=15,chat=NS(id=-42),text="reply",reply_to_message_id=6)
        self.client.get_messages.return_value = Message(id=6,empty=True)
        self.assertEqual(await quote._reply_info(self.client,msg,{}),("Reply","Message unavailable"))
        self.client.get_messages.assert_awaited_once_with(-42,6,replies=0)

    async def test_multi_photo_position(self):
        def png(color):
            stream = io.BytesIO()
            Image.new("RGB",(160,120),color).save(stream,"PNG")
            return stream.getvalue()
        row = ("Cherry","Photo",png("blue"),png("red"),None,None)
        with Image.open(quote._conversation([row]*3)) as card:
            self.assertEqual(max(card.size),512)
            self.assertGreater(card.getpixel((card.width-19,140))[2],200)
            self.assertGreater(card.getpixel((card.width//2,80))[0],200)
            self.assertLess(card.getpixel((card.width//2,20))[0],150)
        row = (*row[:-1],("Kaizen","Hi"))
        with Image.open(quote._conversation([row]*5)) as card:
            self.assertEqual(max(card.size),512)
