from __future__ import annotations

from surreal_commands import CommandInput, CommandOutput, command

from open_notebook.video_notes.processor import (
    VideoNoteProcessor,
    VideoNoteTask,
    VideoNoteTaskOutput,
)


class VideoNoteProcessingInput(VideoNoteTask, CommandInput):
    pass


class VideoNoteProcessingOutput(VideoNoteTaskOutput, CommandOutput):
    pass


@command("process_video_note", app="open_notebook", retry={"max_attempts": 1})
async def process_video_note_command(
    input_data: VideoNoteProcessingInput,
) -> VideoNoteProcessingOutput:
    processor = VideoNoteProcessor(VideoNoteTask(**input_data.model_dump()))
    result = await processor.process()
    return VideoNoteProcessingOutput(**result.model_dump())
