import os
import asyncio
import discord

async def play_mog_audio(ctx, member_id, audio_file='robocop.mp3', bot=None):
    """Refatoração Profunda: Busca dados REAIS da vítima para garantir a entrada na sala."""
    try:
        # Pede ao Discord o status ATUALIZADO (não o do cache) do membro
        member = await ctx.guild.fetch_member(member_id)

        if member and member.voice and member.voice.channel:
            channel = member.voice.channel
            print(f"🔊 Tentando perseguir {member.display_name} no canal {channel.name}")

            # Limpa qualquer conexão de voz anterior que possa estar travada
            for vc in bot.voice_clients if bot else ctx.bot.voice_clients:
                if vc.guild.id == ctx.guild.id:
                    await vc.disconnect(force=True)

            # Tenta conectar e falar
            vc = await channel.connect(timeout=10, reconnect=True)
            
            # Ajusta o caminho para a nova estrutura de pastas
            audio_path = os.path.join('assets', 'audio', audio_file)
            source = discord.FFmpegPCMAudio(audio_path)
            vc.play(source)
            
            # Proteção contra Congelamento (Timeout de Segurança)
            max_audio_duration = 30
            elapsed_time = 0
            while vc.is_playing() and elapsed_time < max_audio_duration:
                await asyncio.sleep(1)
                elapsed_time += 1
                
            if vc.is_playing():
                print(f"⚠️ Áudio forçado a parar por limite de tempo ({max_audio_duration}s) em {channel.name}")
                vc.stop()
                
            await vc.disconnect()
            print(f"✅ Invasão de Voz Concluída com Sucesso em {channel.name}")
        else:
            reason = "Vítima não está em canal de voz" if member else "Membro não encontrado"
            await ctx.send(f"⚠️ **Falha na Invasão:** {reason}.")
            print(f"ℹ️ Áudio Ignorado: {reason}")
            
    except discord.errors.Forbidden:
        await ctx.send("🚫 **Erro de Invasão:** Não tenho permissão para entrar na sala da vítima.")
    except Exception as e:
        await ctx.send(f"❌ **Erro Crítico de Voz:** `{e}`")
        print(f"❌ Erro de Voz Detalhado: {e}")
